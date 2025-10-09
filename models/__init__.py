

from . import mixin_youcan    # doit arriver en premier
from . import mixin_shopify
from . import connector       # hérite du mixin

from . import product
from . import order
from . import sale_order
from . import sync_log
from . import dashboard

from . import ai_chatbot
from . import market_radar     
from . import scraper_service
from . import web_scraper
from . import web_scraper_cards