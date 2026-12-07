from odoo import models, fields


class EventEvent(models.Model):
    _inherit = 'event.event'

    event_banner = fields.Image(
        string='Banner del Evento',
        help='Imagen de banner que se mostrará en el encabezado de la tarjeta del formulario de registro'
    )
    require_full_payment = fields.Boolean(
        string='Requiere pago completo',
        help='Si está marcado, la inscripción desde la web se paga al 100% y no se ofrece '
             'la reserva con anticipo.'
    )
