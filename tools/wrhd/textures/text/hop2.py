# The town's larger poster sheet (256x256_7caa706c98ac8b9e_DXT1): same posters as the small sheet, bigger.
# Text as the original reads; rows too small to read are the original enlarged (t.orig), not new words.
from rl import *
import math
t=Tex('256x256_7caa706c98ac8b9e_DXT1.png')
# the photos and the unreadable rows are kept before the paper is painted
ph=[(16,76,41,103),(53,76,79,103)]
keep=[t.img[t.box(b)[1]:t.box(b)[3],t.box(b)[0]:t.box(b)[2]].copy() for b in ph]
t.paint((3,34,92,141),(242,240,232),4)
for b,k in zip(ph,keep):
    x0,y0,x1,y1=t.box(b); t.img[y0:y1,x0:x1]=k
for b in [(10,58,84,63),(8,66,85,68),(37,123,60,126),(7,136.5,87,139)]: t.orig(b)
BLUE=(52,88,176); RED=(214,58,44); GREY=(120,120,120)
t.text((6,36,88,42.6),'COME TO THE HOP!','gothic',BLUE)
t.text((17,44.8,78,47.2),'2 Shows 7.30 & 10.30 P.M.','condb',RED)
t.text((25,49.8,73,57),'SEPT.18th','cond',BLUE)
def rules(d,K):
    for y in (64.6,73.3,124.4-2.6,134.8):
        d.line((7*K,y*K,87*K,y*K),fill=255,width=max(1,int(K*0.7)))
t.shape(rules,(150,150,150))
t.text((17,69.2,36,71.4),'BUDDY CAULIE','condb',GREY); t.text((54,69.2,77,71.4),'THE COURGETTES','condb',GREY)
def diamond(d,K):
    cx,cy,r=46,70.3,1.2; d.polygon([(cx*K,(cy-r)*K),((cx+r)*K,cy*K),(cx*K,(cy+r)*K),((cx-r)*K,cy*K)],fill=255)
t.shape(diamond,GREY)
def stars(d,K):
    for cx in (9.4,47.2,85):
        pts=[(cx*K+math.sin(k*math.pi/5)*(3.2 if k%2==0 else 1.4)*K, 87.6*K-math.cos(k*math.pi/5)*(3.2 if k%2==0 else 1.4)*K) for k in range(10)]
        d.polygon(pts,fill=255)
t.shape(stars,RED)
t.text((17,106,39,111.4),'ELVIS','cond',BLUE); t.text((10.5,114.8,45.5,121.4),'PARSLEY','cond',BLUE)
t.text((55.5,106,78,111.4),'PAUL','cond',BLUE); t.text((53,114.8,80,121.4),'OKRA','cond',BLUE)
t.text((15.5,128.4,40,131),'BUDDY CAULIE','condb',RED); t.text((50,128.4,81,131),'THE COURGETTES','condb',RED)
# KNOW YOUR ENEMY!
t.erase((2,1,184,29),(235,235,230),110,1)
t.text((4,3,180,27),'KNOW YOUR ENEMY!','heavy',(236,234,226))
# SUMMER IN THE COUNTRY / BY TRAIN
t.erase((108,38,170,59),(225,230,240),70,1)
t.text((114,40,165,49),'SUMMER IN','condb',(240,240,236)); t.text((112,50.5,167,57.5),'THE COUNTRY','condb',(240,240,236))
t.erase((120,123,160,135),(230,226,215),90,1)
t.text((125,125,155,133),'BY TRAIN','condb',(236,232,222))
# BEWARE! THEY ARE THERE.
t.erase((202,1,256,34),(30,25,20),110,1)
t.text((205,2,254,14),'BEWARE!','heavy',(30,26,22))
t.text((220,16,254,24.5),'THEY ARE','xbold',(30,26,22)); t.text((228,25.5,254,33),'THERE.','xbold',(30,26,22))
# FASTER VEG DELIVERY CALL 4835
t.erase((194,152,252,177),(40,80,170),110,1)
t.text((209,155,237.5,160),'FASTER','cond',(44,84,168)); t.text((197,163,249,168),'VEG DELIVERY','cond',(44,84,168))
t.text((209,171,237,175),'CALL 4835','condb',(44,84,168))
# TELL A WARDEN ... NOW!
t.erase_bg((1,148,94,167),(150,190,215),70,1)
t.text((2,152,92,165),'TELL A WARDEN','heavy',(22,22,26))
t.erase((8,220,82,254),(15,15,15),130,1)
t.text((12,224,77,252),'NOW!','heavy',(18,18,18))
# EAT! EAT! EAT!
t.erase((96,144,190,165),(240,220,40),120,1); t.erase((96,144,190,165),(200,40,40),90,1)
t.text((100,147,186,162),'EAT! EAT! EAT!','heavy',(246,222,46),shadow=(10,10,(176,36,32)))
t.save('v_hop2.png')
