"""An agent that looks into flagged documents and explains them to the reviewer.

It can only look things up. It can't approve, reject or change anything.
"""

import json

from anthropic import beta_tool

from .match import company_name, compact


def make_tools(records, history):
    @beta_tool
    def look_up_order(order_number: str) -> str:
        """Get one of our purchase orders: vendor, date, items, quantities and agreed prices.

        Args:
            order_number: For example PO-1001.
        """
        for number, order in records.orders.items():
            if compact(number) == compact(order_number):
                return json.dumps({"order_number": number, **order})
        return "No such order."

    @beta_tool
    def find_orders_by_vendor(vendor: str) -> str:
        """List our purchase orders with a vendor. Useful when an invoice has no order number, or a wrong one.

        Args:
            vendor: Company name.
        """
        found = {n: o for n, o in records.orders.items() if company_name(o["vendor"]) == company_name(vendor)}
        return json.dumps(found) if found else "No orders with this vendor."

    @beta_tool
    def look_up_vendor(vendor: str) -> str:
        """Get a vendor's details on file, including the bank account we normally pay.

        Args:
            vendor: Company name.
        """
        for name, details in records.vendors.items():
            if company_name(name) == company_name(vendor):
                return json.dumps({"name": name, **details})
        return "Not on the vendor list. Vendors on file: " + ", ".join(records.vendors)

    return [look_up_order, find_orders_by_vendor, look_up_vendor]
