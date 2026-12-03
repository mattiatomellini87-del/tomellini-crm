from app.core.migrazioni import esegui_migrazioni
from app.core.models import Base

esegui_migrazioni("core", Base.metadata)
