"""FB FastWatch — Agent intelligent de surveillance des publications Facebook.

Modules :
- config        : configuration (env / secrets Colab) et validation
- database      : historique SQLite (doublons, reprise après interruption)
- post_detector : détection des nouvelles publications (dédoublonnage)
- facebook_monitor : surveillance d'une Page via Meta Graph API
- notification  : notifications Telegram
- comment_manager : module de réaction (commentaire préparé, validation humaine)
- dashboard     : tableau de bord Streamlit

Tous les identifiants passent par les variables d'environnement — jamais
dans le code (voir .env.example).
"""

__version__ = "1.0"
