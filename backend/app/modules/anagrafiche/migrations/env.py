from app.core.migrazioni import esegui_migrazioni
from app.modules.anagrafiche.models import Base

esegui_migrazioni("anagrafiche", Base.metadata)
