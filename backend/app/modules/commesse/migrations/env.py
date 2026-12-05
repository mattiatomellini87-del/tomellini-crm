from app.core.migrazioni import esegui_migrazioni
from app.modules.commesse.models import Base

esegui_migrazioni("commesse", Base.metadata)
