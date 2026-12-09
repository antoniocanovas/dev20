from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .support_content import CONSULTANT_GROUP


class SupportExam(models.Model):
    """ Multiple choice exam: each question has one or more right options. """
    _name = 'support.exam'
    _description = "Exam"
    _inherit = ['support.content.mixin']
    _order = 'sequence, id'

    description = fields.Text()
    question_ids = fields.One2many('support.exam.question', 'exam_id', string="Questions", copy=True)
    question_count = fields.Integer(compute="_compute_question_count", string="Number of questions")
    attempt_ids = fields.One2many('support.exam.attempt', 'exam_id', string="Attempts")
    attempt_count = fields.Integer(compute="_compute_attempt_count", string="Number of attempts")

    @api.depends('question_ids')
    def _compute_question_count(self):
        for exam in self:
            exam.question_count = len(exam.question_ids)

    @api.depends('attempt_ids')
    def _compute_attempt_count(self):
        for exam in self:
            exam.attempt_count = len(exam.attempt_ids)

    def _check_ready(self):
        """ An exam is validated only with questions, each with two options and a right one. """
        for exam in self:
            if not exam.question_ids:
                raise UserError(self.env._("The exam %s has no questions.", exam.name))
            for question in exam.question_ids:
                if len(question.option_ids) < 2 or not question.sudo().option_ids.filtered('is_correct'):
                    raise UserError(self.env._(
                        "The question \"%(question)s\" of the exam %(exam)s needs two options and a right one.",
                        question=question.name, exam=exam.name,
                    ))

    def action_validate(self):
        self._check_consultant()
        self._check_ready()
        return super().action_validate()

    def action_view_attempts(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Attempts"),
            'res_model': 'support.exam.attempt',
            'view_mode': 'list,form',
            'domain': [('exam_id', '=', self.id)],
            'context': {'default_exam_id': self.id},
        }

    def _grade(self, option_ids):
        """ Questions answered right (the options chosen are exactly the right ones) and total. """
        self.ensure_one()
        chosen = set(option_ids)
        right = 0
        for question in self.sudo().question_ids:
            correct = set(question.option_ids.filtered('is_correct').ids)
            if correct and chosen & set(question.option_ids.ids) == correct:
                right += 1
        return right, len(self.question_ids)


class SupportExamQuestion(models.Model):
    _name = 'support.exam.question'
    _description = "Exam question"
    _order = 'exam_id, sequence, id'

    exam_id = fields.Many2one('support.exam', string="Exam", required=True, index=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    name = fields.Text(string="Question", required=True)
    option_ids = fields.One2many('support.exam.option', 'question_id', string="Options", copy=True)
    multiple = fields.Boolean(
        string="Several right options", compute='_compute_multiple', store=True, compute_sudo=True,
        help="The question has more than one right option: shown with check boxes.",
    )
    company_id = fields.Many2one(related='exam_id.company_id', store=True, index=True)

    @api.depends('option_ids.is_correct')
    def _compute_multiple(self):
        for question in self:
            question.multiple = len(question.option_ids.filtered('is_correct')) > 1


class SupportExamOption(models.Model):
    _name = 'support.exam.option'
    _description = "Exam option"
    _order = 'question_id, sequence, id'

    question_id = fields.Many2one('support.exam.question', string="Question", required=True, index=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    name = fields.Char(string="Option", required=True)
    # Hidden to the users: they don't get the solution before answering
    is_correct = fields.Boolean(string="Right", groups=CONSULTANT_GROUP)
    company_id = fields.Many2one(related='question_id.company_id', store=True, index=True)


class SupportExamAttempt(models.Model):
    """ An attempt of a user at an exam, with the options chosen and the grade. Repeatable. """
    _name = 'support.exam.attempt'
    _description = "Exam attempt"
    _order = 'date desc, id desc'
    _rec_name = 'exam_id'

    exam_id = fields.Many2one('support.exam', string="Exam", required=True, index=True, ondelete='cascade')
    user_id = fields.Many2one('res.users', string="User", required=True, index=True, default=lambda self: self.env.user)
    date = fields.Datetime(required=True, default=fields.Datetime.now)
    option_ids = fields.Many2many('support.exam.option', string="Answers")
    right_count = fields.Integer(string="Right answers", compute='_compute_score', store=True)
    question_count = fields.Integer(string="Questions", compute='_compute_score', store=True)
    score = fields.Float(
        string="Grade (%)", compute='_compute_score', store=True, digits=(5, 1), aggregator='avg',
        help="Questions answered right out of all of them, in percent. Kept as it was when answered.",
    )
    company_id = fields.Many2one(related='exam_id.company_id', store=True, index=True)

    # The grade is the one at the time of the attempt: not computed again if the exam changes
    @api.depends('exam_id', 'option_ids')
    def _compute_score(self):
        for attempt in self:
            if not attempt.exam_id:
                attempt.right_count = attempt.question_count = attempt.score = 0
                continue
            right, total = attempt.exam_id._grade(attempt.option_ids.ids)
            attempt.right_count = right
            attempt.question_count = total
            attempt.score = round(100.0 * right / total, 1) if total else 0.0

    @api.constrains('exam_id', 'option_ids')
    def _check_options(self):
        for attempt in self:
            if attempt.option_ids.question_id.exam_id - attempt.exam_id:
                raise ValidationError(self.env._("The answers must be options of the exam."))

    @api.model_create_multi
    def create(self, vals_list):
        attempts = super().create(vals_list)
        # A user answers only the exams they can see (validated, of their company)
        if not self.env.su and not self.env.user.has_group(CONSULTANT_GROUP):
            try:
                attempts.exam_id.check_access('read')
            except AccessError:
                raise AccessError(self.env._("You can't answer this exam.")) from None
        return attempts
