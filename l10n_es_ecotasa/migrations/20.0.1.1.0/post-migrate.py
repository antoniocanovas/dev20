import logging

from odoo import SUPERUSER_ID, api
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """1.0 → 1.1: RII-AEE per company and declaration from the product lines.

    - The instance parameter l10n_es_ecotasa.rii_aee goes to the Spanish companies that have none.
    - The declaration lines of the customer invoices and refunds already posted are generated.
    - The categories of the removed packaging flow are archived.
    """
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    param = env['ir.config_parameter'].sudo()
    # The packaging flow was reserved and never used by products: archive its categories, if any.
    cr.execute("UPDATE l10n_es_ecotasa_category SET active = FALSE WHERE flow = 'packaging' RETURNING id")
    if cr.rowcount:
        _logger.warning("Ecotasa: %s packaging categories archived (the flow no longer exists)", cr.rowcount)
    # res.company.country_id is not stored: filter in Python.
    spanish = env['res.company'].search([]).filtered(lambda company: company.country_id.code == 'ES')
    rii_aee = param.get_str('l10n_es_ecotasa.rii_aee')
    if rii_aee:
        spanish.filtered(lambda company: not company.l10n_es_ecotasa_rii_aee).write(
            {'l10n_es_ecotasa_rii_aee': rii_aee})
    param.search([('key', '=', 'l10n_es_ecotasa.rii_aee')]).unlink()
    moves = env['account.move'].search([
        ('state', '=', 'posted'), ('move_type', 'in', ('out_invoice', 'out_refund')),
        ('company_id', 'in', spanish.ids)])
    for move in moves:
        try:
            with cr.savepoint():
                move._l10n_es_ecotasa_update_declaration()
        except UserError as error:
            _logger.warning("Ecotasa declaration of %s not generated: %s", move.display_name, error)
