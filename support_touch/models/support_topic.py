from odoo import api, fields, models
from odoo.modules.db import create_categories

# Category of the modules (path of ir.module.category, as in the manifests) of each topic of
# data/support_topic_data.xml
SUPPORT_TOPIC_CATEGORIES = {
    'topic_sales': 'Sales/Sales',
    'topic_crm': 'Sales/CRM',
    'topic_point_of_sale': 'Sales/Point of Sale',
    'topic_subscriptions': 'Sales/Subscriptions',
    'topic_sign': 'Sales/Sign',
    'topic_accounting': 'Accounting/Accounting',
    'topic_inventory': 'Supply Chain/Inventory',
    'topic_purchase': 'Supply Chain/Purchase',
    'topic_manufacturing': 'Supply Chain/Manufacturing',
    'topic_plm': 'Supply Chain/Product Lifecycle Management (PLM)',
    'topic_quality': 'Supply Chain/Quality',
    'topic_maintenance': 'Supply Chain/Maintenance',
    'topic_project': 'Services/Project',
    'topic_timesheets': 'Services/Timesheets',
    'topic_helpdesk': 'Services/Helpdesk',
    'topic_appointment': 'Services/Appointment',
    'topic_databases': 'Services/Databases',
    'topic_employees': 'Human Resources/Employees',
    'topic_recruitment': 'Human Resources/Recruitment',
    'topic_time_off': 'Human Resources/Time Off',
    'topic_attendances': 'Human Resources/Attendances',
    'topic_expenses': 'Human Resources/Expenses',
    'topic_payroll': 'Human Resources/Payroll',
    'topic_planning': 'Human Resources/Planning',
    'topic_appraisals': 'Human Resources/Appraisals',
    'topic_approvals': 'Human Resources/Approvals',
    'topic_referrals': 'Human Resources/Referrals',
    'topic_fleet': 'Human Resources/Fleet',
    'topic_lunch': 'Human Resources/Lunch',
    'topic_frontdesk': 'Human Resources/Frontdesk',
    'topic_email_marketing': 'Marketing/Email Marketing',
    'topic_marketing_automation': 'Marketing/Marketing Automation',
    'topic_social_marketing': 'Marketing/Social Marketing',
    'topic_events': 'Marketing/Events',
    'topic_surveys': 'Marketing/Surveys',
    'topic_marketing_card': 'Marketing/Marketing Card',
    'topic_website': 'Website/Website',
    'topic_elearning': 'Website/eLearning',
    'topic_live_chat': 'Website/Live Chat',
    'topic_discuss': 'Productivity/Discuss',
    'topic_calendar': 'Productivity/Calendar',
    'topic_documents': 'Productivity/Documents',
    'topic_knowledge': 'Productivity/Knowledge',
    'topic_todo': 'Productivity/To-Do',
    'topic_data_cleaning': 'Productivity/Data Cleaning',
    'topic_phone': 'Productivity/Phone',
    'topic_room': 'Productivity/Room',
    'topic_whatsapp': 'Productivity/WhatsApp',
    'topic_studio': 'Customizations/Studio',
    'topic_iot': 'Administration/IoT',
    'topic_esg': 'ESG',
}


class SupportTopic(models.Model):
    """ Topic of the content, based on a category of modules (Sales, Purchase, Inventory...).
    Without a company it is shared by all of them. """
    _name = 'support.topic'
    _description = "Support topic"
    _order = 'sequence, name, id'

    name = fields.Char(required=True, translate=True)
    category_id = fields.Many2one('ir.module.category', string="Module category", ondelete='set null')
    sequence = fields.Integer(default=10)
    company_id = fields.Many2one('res.company', string="Company", index=True)
    active = fields.Boolean(default=True)

    @api.model
    def _link_module_categories(self):
        """ Link the topics of departure to their category of modules.

        The categories of the Enterprise applications don't exist in a Community database: they
        are created as Odoo does when it lists the modules (same path and external id,
        base.module_category_<path>), so that Odoo uses them if those modules come later.
        """
        for xmlid, path in SUPPORT_TOPIC_CATEGORIES.items():
            topic = self.env.ref(f'support_touch.{xmlid}', raise_if_not_found=False)
            if topic and not topic.category_id:
                topic.category_id = create_categories(self.env.cr, path.split('/'))
