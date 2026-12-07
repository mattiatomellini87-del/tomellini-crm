from app.core.migrazioni import esegui_migrazioni
from app.modules.configuratore.models import Base

esegui_migrazioni("configuratore", Base.metadata)
