from rl import *
t=Tex('256x256_1d8fb92aa01174d3_DXT3.png')
RED=(205,40,48); DARK=(60,40,40); HL=(245,240,230)
for b in [(150,113,252,150),(155,151,250,180),(160,180,246,217)]:
    t.erase(b,RED,95,1); t.erase(b,(70,50,50),70,1)
t.text((161,120,238,143),'VEG','ultra',RED,outline=(7,HL),shadow=(14,14,DARK))
t.text((172,156,234,175),'-B-','ultra',RED,outline=(7,HL),shadow=(14,14,DARK))
t.text((172,185,232,211),'BIG','ultra',RED,outline=(7,HL),shadow=(14,14,DARK))
t.paint((180,219,230,233),(58,64,58),3)
t.shape(lambda d,K: d.rectangle((180*K+K*0.6,219*K+K*0.6,230*K-K*0.6,233*K-K*0.6),outline=255,width=max(1,int(K*0.45))),(200,200,186))
t.text((183,221,227,231),'TONIC','romanb',(222,222,208))
t.save('v_bottle.png')
