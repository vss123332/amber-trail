import sys,os,cv2 as cv,numpy as np,PIL.Image,tkinter,ssl,bot,beesmas,AmberTrail as a,ui,pinerun as p,atlas,console,report,hourly,hotbar,patterns
I=lambda f:cv.cvtColor(cv.imread(sys.argv[1]+'/'+f),cv.COLOR_BGR2RGB)
q=atlas.locate(cv.resize(I('lost_bare.jpg'),(640,360),interpolation=cv.INTER_AREA));assert p.sure(q) and q[4]==0
p.find_tokens(I('lost_bare.jpg'));tkinter.Tcl();ssl.create_default_context();print('frozen',getattr(sys,'frozen',False),ui.VERSION,'place',[round(float(v),2) for v in q],'OK')
