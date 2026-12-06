from app.core.migrazioni import esegui_migrazioni
from app.modules.preventivi.models import Base

esegui_migrazioni("preventivi", Base.metadata)
