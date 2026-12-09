def post_init_hook(env):
    """Store the ECOTASA product created by the module in the instance parameter."""
    product = env.ref('l10n_es_ecotasa.product_ecotasa', raise_if_not_found=False)
    if product:
        env['ir.config_parameter'].sudo().set_int('l10n_es_ecotasa.product_id', product.id)
