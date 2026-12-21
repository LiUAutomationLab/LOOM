"""Build the knowledge-graph index of the model library (writes standard.db and user.db to MT_INDEX)."""
import time
from paths import MODELS, INDEX
from mt_knowledge import KnowledgeIndex
INDEX.mkdir(parents=True, exist_ok=True)
t = time.time()
KnowledgeIndex(str(MODELS), storage=str(INDEX)).sync()
print('index written to', INDEX, 'in', round(time.time() - t, 1), 's')
