from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SupportMediaMixin(models.AbstractModel):
    """ A video or a podcast: an external link or a file. """
    _name = 'support.media.mixin'
    _description = "Support media"
    _inherit = ['support.content.mixin']

    description = fields.Text()
    url = fields.Char(string="URL", help="External link (YouTube, Vimeo, a direct file...).")
    file = fields.Binary(attachment=True)
    file_name = fields.Char()

    @api.constrains('url', 'file')
    def _check_source(self):
        for media in self:
            if not media.url and not media.file:
                raise ValidationError(self.env._("%s needs a URL or a file.", media.name))


class SupportVideo(models.Model):
    _name = 'support.video'
    _description = "Video tutorial"
    _inherit = ['support.media.mixin']
    _order = 'sequence, id'


class SupportPodcast(models.Model):
    _name = 'support.podcast'
    _description = "Podcast"
    _inherit = ['support.media.mixin']
    _order = 'sequence, id'
