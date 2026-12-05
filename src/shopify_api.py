"""Shopify GraphQL integration. No mutations are retried automatically."""
import hashlib, json, re, time
from pathlib import Path
from lazy import lazy_module  # heavy libraries load on first use
requests = lazy_module('requests')

API_VERSION='2026-07'
SEARCH='''query Search($q: String!) { products(first: 30, query: $q) { nodes { id title handle } } }'''
PRODUCT='''query Product($id: ID!, $cursor: String) { product(id: $id) { id title media(first: 100, after: $cursor) { nodes { id alt status mediaContentType } pageInfo { hasNextPage endCursor } } } }'''
STAGE='''mutation Stage($input: [StagedUploadInput!]!) { stagedUploadsCreate(input: $input) { stagedTargets { url resourceUrl parameters { name value } } userErrors { field message } } }'''
ATTACH='''mutation Attach($product: ProductUpdateInput!, $media: [CreateMediaInput!]) { productUpdate(product: $product, media: $media) { product { id } userErrors { field message } } }'''
REORDER='''mutation Reorder($id: ID!, $moves: [MoveInput!]!) { productReorderMedia(id: $id, moves: $moves) { job { id done } mediaUserErrors { field message } } }'''
JOB='''query Job($id: ID!) { job(id: $id) { id done } }'''
MIME={'.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.mp4':'video/mp4','.mov':'video/quicktime'}
def media_type(path):
    """('IMAGE' | 'VIDEO', mime type) for an exported file."""
    suffix=Path(path).suffix.lower()
    if suffix not in MIME: raise ValueError(f'Shopify upload does not support {suffix or "this"} files.')
    return ('VIDEO' if MIME[suffix].startswith('video/') else 'IMAGE'),MIME[suffix]

class Shopify:
    def __init__(self,shop,token):
        shop=shop.strip().lower().removeprefix('https://').rstrip('/')
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]*\.myshopify\.com',shop): raise ValueError('Use the store’s permanent name.myshopify.com domain.')
        if not token.strip(): raise ValueError('Enter a Shopify Admin API access token.')
        self.shop=shop; self.token=token.strip()
    def gql(self,query,variables):
        try:
            r=requests.post(f'https://{self.shop}/admin/api/{API_VERSION}/graphql.json',headers={'X-Shopify-Access-Token':self.token},json={'query':query,'variables':variables},timeout=90)
        except requests.RequestException:
            raise RuntimeError('Shopify connection interrupted. A write may have completed; check the product before retrying.') from None
        if not r.ok: raise RuntimeError(f'Shopify HTTP {r.status_code}. Check token, store domain and API permissions.')
        data=r.json()
        if data.get('errors'): raise RuntimeError('Shopify: '+'; '.join(e['message'] for e in data['errors']))
        return data['data']
    @staticmethod
    def check(payload):
        errors=payload.get('userErrors',[])+payload.get('mediaUserErrors',[])
        if errors: raise RuntimeError('; '.join(e['message'] for e in errors))
        return payload
    def search(self,q): return self.gql(SEARCH,{'q':q})['products']['nodes']
    def media(self,pid):
        all_media=[]; cursor=None; title=''
        while True:
            p=self.gql(PRODUCT,{'id':pid,'cursor':cursor})['product']
            if not p: raise ValueError('Product was deleted or is inaccessible.')
            title=p['title']; m=p['media']; all_media.extend(m['nodes'])
            if not m['pageInfo']['hasNextPage']: return title,all_media
            cursor=m['pageInfo']['endCursor']
    def attach(self,pid,item,existing,state,state_path,log):
        """Stage, transfer and attach one exported file (image or video); returns its media id.
        ``existing`` is updated in place with the product's media after attaching."""
        path=Path(item['file']); digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if digest!=item['sha256']: raise ValueError('An exported file changed. Export again before upload.')
        key=hashlib.sha256((self.shop+pid+digest+item['alt']).encode()).hexdigest()
        saved=state.get(key)
        if saved and saved['id'] in {m['id'] for m in existing}:
            found=next(m for m in existing if m['id']==saved['id'])
            if found['status']=='FAILED': raise RuntimeError('Previously uploaded media failed Shopify processing. Check product media before retrying.')
            log('Already uploaded: '+path.name); return saved['id']
        # Refuse ambiguous reattachment after interrupted writes; user checks Shopify.
        conflicts=[m for m in existing if m['alt']==item['alt']]
        if conflicts: raise RuntimeError(f'An existing image or video on this product has the alt text "{item["alt"]}". Check Shopify before retrying, or change the view label and re-export.')
        kind,mime=media_type(path)
        stage={'filename':path.name,'mimeType':mime,'resource':'VIDEO' if kind=='VIDEO' else 'PRODUCT_IMAGE','httpMethod':'POST'}
        if kind=='VIDEO': stage['fileSize']=str(path.stat().st_size)
        target=self.check(self.gql(STAGE,{'input':[stage]})['stagedUploadsCreate'])['stagedTargets'][0]
        with path.open('rb') as f:
            try:
                r=requests.post(target['url'],data=[(p['name'],p['value']) for p in target['parameters']],files={'file':(path.name,f,mime)},timeout=120 if kind=='IMAGE' else 1800)
            except requests.RequestException: raise RuntimeError('Staged file transfer failed. Nothing was attached for this file.') from None
            if not r.ok: raise RuntimeError(f'Staged transfer failed: HTTP {r.status_code}.')
        before={m['id'] for m in existing}
        self.check(self.gql(ATTACH,{'product':{'id':pid},'media':[{'originalSource':target['resourceUrl'],'mediaContentType':kind,'alt':item['alt']}]})['productUpdate'])
        for _ in range(15):
            _,existing[:]=self.media(pid)
            new=[m for m in existing if m['id'] not in before and m['alt']==item['alt']]
            if new: break
            time.sleep(2)
        if len(new)!=1: raise RuntimeError('Could not identify the attached media. Check Shopify before retrying; upload stopped.')
        mid=new[0]['id']
        state[key]={'id':mid,'product':pid,'file':path.name}
        temp=state_path.with_suffix('.tmp'); temp.write_text(json.dumps(state,indent=2)); temp.replace(state_path)
        log('Attached: '+path.name)
        return mid
    def upload(self,pid,images,state_path,log):
        state_path=Path(state_path)
        state=json.loads(state_path.read_text()) if state_path.exists() else {}
        title,existing=self.media(pid); ids=[]
        # Duplicate prevention uses the local success ledger, scoped to store/product/content/alt.
        for im in images: ids.append(self.attach(pid,im,existing,state,state_path,log))
        for _ in range(30):
            _,existing=self.media(pid); statuses={m['id']:m['status'] for m in existing}
            if any(statuses.get(mid)=='FAILED' for mid in ids): raise RuntimeError('Shopify could not process an uploaded image. Check the product media.')
            if all(statuses.get(mid)=='READY' for mid in ids): break
            time.sleep(2)
        else: raise RuntimeError('Images are attached but still processing. Re-run upload later to check and order them; ledger prevents duplicates.')
        # The photos go first, except that a product video keeps the second position.
        video=next((m['id'] for m in existing if m.get('mediaContentType')=='VIDEO' and m['id'] not in ids),None)
        order=ids[:1]+[video]+ids[1:] if video and ids else list(ids)
        if not self.reorder(pid,order): raise RuntimeError('Uploaded successfully; ordering is still pending. Check Shopify.')
        _,final=self.media(pid)
        expected={mid:im['alt'] for mid,im in zip(ids,images)}
        if any(m['alt']!=expected[m['id']] for m in final if m['id'] in expected): raise RuntimeError('Images attached, but alt-text verification failed. Check Shopify.')
        if [m['id'] for m in final[:len(order)]]!=order: raise RuntimeError('Images uploaded, but order verification failed. Check product media.')
        log(f'Verified {len(ids)} images on {title}'+(' (the video stays second)' if video and ids else '')+'. Existing photos retained after this batch.')
    def reorder(self,pid,order):
        """Move ``order`` (media ids) to positions 0, 1, … and wait for Shopify's job. False if it is still pending."""
        job=self.check(self.gql(REORDER,{'id':pid,'moves':[{'id':mid,'newPosition':str(i)} for i,mid in enumerate(order)]})['productReorderMedia'])['job']
        if job:
            for _ in range(30):
                if self.gql(JOB,{'id':job['id']})['job']['done']: return True
                time.sleep(2)
            return False
        return True
    def place_video(self,pid,mid,log):
        """Put the video in the second position (first when it is the only media) and verify it."""
        _,existing=self.media(pid); ids=[m['id'] for m in existing]
        if mid not in ids: raise RuntimeError('The uploaded video is no longer on the product. Check Shopify.')
        position=min(1,len(ids)-1)
        if ids.index(mid)!=position:
            if not self.reorder(pid,[mid] if position==0 else [ids[0] if ids[0]!=mid else ids[1],mid]):
                raise RuntimeError('Video uploaded; moving it to the second position is still pending. Check Shopify.')
            _,existing=self.media(pid); ids=[m['id'] for m in existing]
            if mid not in ids or ids.index(mid)!=position:
                raise RuntimeError('Video uploaded, but it could not be verified in the second position. Check product media.')
        log('The video is in the second position.' if position==1 else 'The video is the only media, so it is first.')
    def upload_video(self,pid,video,state_path,log,wait=600):
        """Attach the exported 360 rotation video and move it to the second position.

        Returns 'ready', or 'processing' when Shopify is still transcoding after ``wait`` s
        (the video then appears on the product by itself; the ledger prevents duplicates)."""
        state_path=Path(state_path)
        state=json.loads(state_path.read_text()) if state_path.exists() else {}
        title,existing=self.media(pid)
        mid=self.attach(pid,video,existing,state,state_path,log)
        deadline=time.time()+wait
        while True:
            _,existing=self.media(pid); found=next((m for m in existing if m['id']==mid),None)
            if found is None: raise RuntimeError('The uploaded video is no longer on the product. Check Shopify.')
            if found['alt']!=video['alt']: raise RuntimeError('Video attached, but alt-text verification failed. Check Shopify.')
            if found['status']=='FAILED': raise RuntimeError('Shopify could not process the video. Check the product media.')
            if found['status']=='READY':
                self.place_video(pid,mid,log); log(f'Verified the 360 rotation video on {title}.'); return 'ready'
            if time.time()>deadline:
                self.place_video(pid,mid,log)
                log('Video attached; Shopify is still processing it. It appears on the product when processing finishes.'); return 'processing'
            log('Shopify is processing the video…'); time.sleep(5)


def request_access_token(shop,client_id,client_secret,details=False):
    """Client-credentials token. With ``details=True`` returns (token, expires_in seconds)."""
    client=Shopify(shop,'placeholder')
    if not client_id.strip() or not client_secret.strip(): raise ValueError('Enter the app Client ID and Client Secret.')
    try:
        r=requests.post(f'https://{client.shop}/admin/oauth/access_token',data={'grant_type':'client_credentials','client_id':client_id.strip(),'client_secret':client_secret.strip()},timeout=45)
    except requests.RequestException: raise RuntimeError('Could not connect to Shopify token endpoint.') from None
    if not r.ok: raise RuntimeError(f'Token request failed (HTTP {r.status_code}). Install the app first; app and store must belong to the same Shopify organization.')
    data=r.json()
    return (data['access_token'],int(data.get('expires_in') or 86399)) if details else data['access_token']


# --- 24-hour token record --------------------------------------------------------
# The record holds the shop, expiry and a short fingerprint of the token, never the
# token itself, so the app knows after a restart whether the current token is a
# still-valid 24-hour token obtained here.
def token_fingerprint(token):
    return hashlib.sha256(token.strip().encode()).hexdigest()[:16]


def normalise_shop(shop):
    return shop.strip().lower().removeprefix('https://').rstrip('/')


def save_token_record(path,shop,token,expires_at):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps({'shop':normalise_shop(shop),'token':token_fingerprint(token),'expires_at':float(expires_at)}),encoding='utf-8')
    temp.replace(path)


def read_token_record(path):
    try:
        data=json.loads(Path(path).read_text(encoding='utf-8'))
        return data if isinstance(data,dict) else None
    except (OSError,ValueError):
        return None


def token_valid(record,shop,token,now=None,margin=300):
    """True when ``token`` is the recorded 24-hour token for ``shop`` with > ``margin`` s left."""
    if not record or not token.strip():return False
    now=time.time() if now is None else now
    return (record.get('shop')==normalise_shop(shop) and record.get('token')==token_fingerprint(token)
            and float(record.get('expires_at',0))-margin>now)
