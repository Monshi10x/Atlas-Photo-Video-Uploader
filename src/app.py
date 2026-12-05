import app_icon
from studio_v5 import App
if __name__=='__main__':
 app_icon.set_app_id()   # before the first window, so the taskbar shows the app icon
 App().mainloop()
