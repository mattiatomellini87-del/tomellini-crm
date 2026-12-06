from app.core.migrazioni import esegui_migrazioni
from app.modules.cantieri.models import Base

esegui_migrazioni("cantieri", Base.metadata)
