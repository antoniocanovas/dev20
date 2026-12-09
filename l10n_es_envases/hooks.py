def post_init_hook(env):
    """Store the packaging contribution product created by the module in the instance parameter."""
    product = env.ref('l10n_es_envases.product_envases', raise_if_not_found=False)
    if product:
        env['ir.config_parameter'].sudo().set_int('l10n_es_envases.product_id', product.id)
