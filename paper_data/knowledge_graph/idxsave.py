import sys, pathlib; sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
import sys,time,json; sys.dont_write_bytecode=True
from mt_knowledge import KnowledgeIndex
from pathlib import Path
from paths import MODELS, INDEX
k=KnowledgeIndex(str(MODELS),storage=str(INDEX))
for pid,f in [('db88f73f37654c5ba838d2482c55e2a1','AircraftConfiguratorV2__db88f73f37654c5ba838d2482c55e2a1/Aircraft.mt'),('e6b7020f955a4ebc88f0ebd3831c0492','BIWFixtures__e6b7020f955a4ebc88f0ebd3831c0492/FloorFixture.mt'),('c9a5cef82b644747ae86e2087869134b','ModularIndustrialRobot__c9a5cef82b644747ae86e2087869134b/ModularIndustrialRobot.mt')]:
    p=MODELS/'User Library'/f; src=p.read_text(encoding='utf-8')
    t=time.time(); k.sync(pid); base=time.time()-t
    p.write_text(src+'\n// probe\n',encoding='utf-8')
    t=time.time(); k.sync(pid); dt=time.time()-t
    p.write_text(src,encoding='utf-8'); k.sync(pid)
    print(pid[:6],'unchanged resync',round(base,2),'s; after saving one class',round(dt,2),'s')
