from app.tools.cancel_order import CancelOrderTool
from app.tools.check_product_stock import CheckProductStockTool
from app.tools.create_support_ticket import CreateSupportTicketTool
from app.tools.escalate_to_human import EscalateToHumanTool
from app.tools.get_customer import GetCustomerTool
from app.tools.get_customer_orders import GetCustomerOrdersTool
from app.tools.get_order import GetOrderTool
from app.tools.search_faq import SearchFAQTool
from app.tools.search_products import SearchProductsTool


def all_tools():
    return [
        GetCustomerTool(),
        GetOrderTool(),
        GetCustomerOrdersTool(),
        SearchProductsTool(),
        CheckProductStockTool(),
        CreateSupportTicketTool(),
        CancelOrderTool(),
        EscalateToHumanTool(),
        SearchFAQTool(),
    ]
