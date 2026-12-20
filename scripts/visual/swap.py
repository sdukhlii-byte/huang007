import cv2, numpy as np
V="/home/claude/viz/"
J={
 "hero-orden":("s_dia1",[(155,800),(250,793),(343,1045),(230,1072)]),
 "en-camino":("s_dia1",[(830,505),(945,513),(848,745),(730,765)]),
 "oferta-30dias":("s_miplan",[(1360,825),(1472,833),(1390,915),(1280,895)]),
 "oto-audio":("s_audio",[(1250,435),(1330,440),(1298,715),(1200,705)]),
}
for k,(scr,q) in J.items():
    im=cv2.imread(f"src/{k}.png").astype(np.float32)
    c=np.mean(q,axis=0); q=[tuple(c+(np.array(p)-c)*1.02) for p in q]
    s=cv2.imread(V+scr+"_sb.png")
    qw=max(np.hypot(q[1][0]-q[0][0],q[1][1]-q[0][1]),np.hypot(q[2][0]-q[3][0],q[2][1]-q[3][1]))
    while s.shape[1]>qw*2.2: s=cv2.pyrDown(s)
    h,w=s.shape[:2]
    a=np.zeros((h,w),np.float32); r=int(w*.09)
    cv2.rectangle(a,(r,0),(w-r,h),1,-1); cv2.rectangle(a,(0,r),(w,h-r),1,-1)
    for cx,cy in [(r,r),(w-r,r),(r,h-r),(w-r,h-r)]: cv2.circle(a,(cx,cy),r,1,-1)
    M=cv2.getPerspectiveTransform(np.float32([(0,0),(w,0),(w,h),(0,h)]),np.float32(q))
    H,W=im.shape[:2]
    ws=cv2.warpPerspective(s,M,(W,H),flags=cv2.INTER_LINEAR).astype(np.float32); ws=cv2.GaussianBlur(ws,(0,0),0.6)
    wa=cv2.warpPerspective(a,M,(W,H),flags=cv2.INTER_LINEAR)
    # piel (pulgar, dedos) no se pinta
    hsv=cv2.cvtColor(im.astype(np.uint8),cv2.COLOR_BGR2HSV)
    skin=((hsv[:,:,0]<25)&(hsv[:,:,1]>55)&(hsv[:,:,2]>60)).astype(np.float32)
    skin=cv2.dilate(skin,np.ones((5,5),np.uint8)); skin=cv2.GaussianBlur(skin,(5,5),0)
    m=np.clip(wa-(skin if k in ('email-plan','en-camino') else 0),0,1); m=cv2.GaussianBlur(m,(3,3),0)[...,None]
    # igualar luz: tinte cálido y brillo del área original
    orig_mean=(im*m).sum((0,1))/max(m.sum(),1); new_mean=(ws*m).sum((0,1))/max(m.sum(),1)
    ws=ws*(orig_mean/new_mean)*0.5+ws*0.5; ws=ws*0.88+orig_mean*0.12
    out=im*(1-m)+ws*m
    cv2.imwrite(f"fix/{k}.png",np.clip(out,0,255).astype(np.uint8))
    x0=int(max(0,min(p[0] for p in q)-60)); y0=int(max(0,min(p[1] for p in q)-60)); x1=int(max(p[0] for p in q)+60); y1=int(max(p[1] for p in q)+60)
    cv2.imwrite(f"fix/z_{k}.png",np.clip(out,0,255).astype(np.uint8)[y0:y1,x0:x1])
    print(k)
