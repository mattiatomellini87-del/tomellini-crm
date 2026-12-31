from app.core.migrazioni import esegui_migrazioni
from app.modules.integrazioni.models import Base

esegui_migrazioni("integrazioni", Base.metadata)
