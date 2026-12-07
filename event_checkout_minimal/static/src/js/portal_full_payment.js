/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

// Odoo only honors `showPaymentModal` when the order offers a down payment. Open the payment
// modal as well for the orders that must be paid in full.
publicWidget.registry.PortalFullPayment = publicWidget.Widget.extend({
    selector: '.o_portal_sale_sidebar',

    /**
     * @override
     */
    start: function () {
        const params = new URLSearchParams(window.location.search);
        const hasDownPayment = this.el.querySelector(
            'button[name="o_sale_portal_amount_total_button"]'
        );
        const payNowButton = this.el.querySelector('#o_sale_portal_paynow');
        if (params.get('showPaymentModal') === 'true' && !hasDownPayment && payNowButton) {
            payNowButton.click();
        }
        return this._super.apply(this, arguments);
    },
});

export default publicWidget.registry.PortalFullPayment;
