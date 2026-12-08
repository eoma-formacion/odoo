from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestFullPayment(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.write(
            {"portal_confirmation_pay": True, "prepayment_percent": 0.2}
        )
        cls.website = cls.env["website"].search(
            [("company_id", "=", cls.env.company.id)], limit=1
        )
        cls.partner = cls.env["res.partner"].create(
            {"name": "Test Full Payment", "email": "full.payment@example.com"}
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "Test Event Registration",
                "type": "service",
                "service_tracking": "event",
                "taxes_id": False,
            }
        )
        cls.online = cls._create_event("Online", 360, require_full_payment=True)
        cls.online_2 = cls._create_event("Online 2", 100, require_full_payment=True)
        cls.onsite = cls._create_event("Onsite", 1000)

    @classmethod
    def _create_event(cls, name, price, **values):
        now = fields.Datetime.now()
        return cls.env["event.event"].create(
            {
                "name": f"Test {name}",
                "date_begin": now + timedelta(days=10),
                "date_end": now + timedelta(days=11),
                "is_published": True,
                "event_ticket_ids": [
                    (
                        0,
                        0,
                        {
                            "name": f"Ticket {name}",
                            "product_id": cls.product.id,
                            "price": price,
                        },
                    )
                ],
                **values,
            }
        )

    def _create_order(self, events, website=True):
        return self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "website_id": self.website.id if website else False,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": self.product.id,
                            "price_unit": event.event_ticket_ids.price,
                            "event_id": event.id,
                            "event_ticket_id": event.event_ticket_ids.id,
                        },
                    )
                    for event in events
                ],
            }
        )

    def _checkout(self, event):
        person = {
            "name": "Test Full Payment",
            "email": "full.payment@example.com",
            "phone": "+34600000000",
        }
        result = self.make_jsonrpc_request(
            "/event/checkout/create_order",
            {
                "event_id": event.id,
                "attendees": [{**person, "ticket_id": event.event_ticket_ids.id}],
            },
        )
        self.assertTrue(result.get("success"), result)
        return self.env["sale.order"].browse(result["order_id"]), result["portal_url"]

    def test_order_rule(self):
        order = self._create_order(self.online + self.online_2)
        order._apply_event_prepayment()
        self.assertEqual(order.prepayment_percent, 1.0)
        self.assertEqual(order._get_prepayment_required_amount(), order.amount_total)

        mixed = self._create_order(self.online + self.onsite)
        mixed._apply_event_prepayment()
        self.assertEqual(mixed.prepayment_percent, 0.2)

    def test_cart_changed_after_full_payment(self):
        order = self._create_order(self.online)
        order._apply_event_prepayment()
        self.assertEqual(order.prepayment_percent, 1.0)
        order.order_line.copy(
            {
                "order_id": order.id,
                "event_id": self.onsite.id,
                "event_ticket_id": self.onsite.event_ticket_ids.id,
            }
        )
        order._apply_event_prepayment()
        self.assertEqual(order.prepayment_percent, 0.2)

    def test_sales_quotation_untouched(self):
        order = self._create_order(self.online, website=False)
        order._apply_event_prepayment()
        self.assertEqual(order.prepayment_percent, 0.2)
        order.prepayment_percent = 0.5
        order._apply_event_prepayment()
        self.assertEqual(order.prepayment_percent, 0.5)

    def test_checkout_page(self):
        page = self.url_open(f"/event/{self.online.id}/register").text
        self.assertIn("Pago completo al inscribirse", page)
        self.assertNotIn("Reserva con solo el 20%", page)
        self.assertNotIn("deposit-info-box", page)

        page = self.url_open(f"/event/{self.onsite.id}/register").text
        self.assertNotIn("Pago completo al inscribirse", page)
        self.assertIn("Reserva con solo el 20%", page)
        self.assertIn("deposit-info-box", page)

    def test_checkout_order_full_payment(self):
        order, portal_url = self._checkout(self.online)
        self.assertEqual(order.prepayment_percent, 1.0)
        self.assertEqual(order._get_prepayment_required_amount(), 360)
        page = self.url_open(portal_url).text
        self.assertIn("o_sale_portal_paynow", page)
        self.assertNotIn("o_sale_portal_amount_prepayment_button", page)

    def test_checkout_order_down_payment(self):
        order, portal_url = self._checkout(self.onsite)
        self.assertEqual(order.prepayment_percent, 0.2)
        self.assertEqual(order._get_prepayment_required_amount(), 200)
        self.assertIn(
            "o_sale_portal_amount_prepayment_button", self.url_open(portal_url).text
        )

    def test_cart_route(self):
        """The regular cart goes through the route of bm_website_sale_downpayment."""
        module = self.env["ir.module.module"]._get("bm_website_sale_downpayment")
        if module.state != "installed":
            self.skipTest("bm_website_sale_downpayment is not installed")
        order = self._create_order(self.online)
        self.url_open(f"/website/sale/prepayment/{order.id}")
        self.assertEqual(order.prepayment_percent, 1.0)
