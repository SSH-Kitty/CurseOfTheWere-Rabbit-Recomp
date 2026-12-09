from rl import *
t=Tex('256x256_f11a5b42df94a817_DXT3.png')
CREAM=(226,213,190); GREEN=(58,72,40); WH=(246,242,220); RING=(226,216,196)
t.clear((0,2,256,50),CREAM); t.clear((0,50,145,79),GREEN); t.clear((6,79,130,121),GREEN)
t.clear((130,119,256,171),WH); t.clear((0,202,152,256),RING); t.clear((152,212,218,251),WH)
t.text((2,5,251,47),"ARKWRIGHT'S",'roman',CREAM)
t.text((2,53,139,75),'TOTTINGTON HALL','romanb',GREEN)
t.text((10,81,126,118),'KEEP OUT','romanb',GREEN)
t.text((135,122,252,140),'WALLABY','gothicb',WH)
t.text((132,150,252,168),'GARDENS','gothicb',WH)
def rings(d,K):
    for cx in (25.6,75,125):
        for r,w in ((23,2.2),(19.6,1.3)):
            d.ellipse(((cx-r)*K,(230-r)*K,(cx+r)*K,(230+r)*K),outline=255,width=int(w*K))
t.shape(rings,RING)
for n,cx in (('1',25.6),('2',75),('3',125)): t.text((cx-10,215,cx+10,245),n,'roman',RING,fit='h')
t.text((155,215,213,228),'TICKET','gothicb',WH)
t.text((157,237,212,248),'OFFICE','gothicb',WH)
t.save('v_dec2.png')
