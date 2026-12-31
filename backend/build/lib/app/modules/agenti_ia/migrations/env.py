from app.core.migrazioni import esegui_migrazioni
from app.modules.agenti_ia.models import Base

esegui_migrazioni("agenti_ia", Base.metadata)
