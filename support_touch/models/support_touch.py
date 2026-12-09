from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import plaintext2html

from .support_content import CONSULTANT_GROUP
from .support_progress import PROGRESS_MODELS
from .support_recent import RECENT_MODELS

# The sections of the screen with their model
SECTION_MODELS = {
    'chats': 'support.chat',
    'cards': 'support.card',
    'exams': 'support.exam',
    'videos': 'support.video',
    'podcasts': 'support.podcast',
    'tickets': 'support.ticket',
}
# Sections with "In progress" and "Archived" for each user (see support.progress)
PROGRESS_SECTIONS = {section for section in PROGRESS_MODELS.values()}
# Sections whose video or audio is resumed where the user stopped
MEDIA_SECTIONS = ('videos', 'podcasts')
# Elements listed at once in a section
ITEM_LIMIT = 200
MAX_TICKET_NAME = 200
MAX_TICKET_DESCRIPTION = 10000


def is_record_id(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class SupportTouch(models.AbstractModel):
    """ What the touch screen asks the server for. The access is the one of the user: the
    content listed is the one they can read (validated and of their company, or all of it for
    a consultant). """
    _name = 'support.touch'
    _description = "Support touch screen"

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _user_lang(self):
        """ The portal doesn't send the language of the user with its calls: the texts made
        here (states, the reply of the chat, errors) are in it anyway. """
        lang = self.env.user.lang
        return self.with_context(lang=lang) if lang and self.env.lang != lang else self

    @api.model
    def _is_consultant(self):
        return self.env.user.has_group(CONSULTANT_GROUP)

    @api.model
    def _get_model(self, section):
        if section not in SECTION_MODELS:
            raise ValidationError(self.env._("Unknown section."))
        return self.env[SECTION_MODELS[section]]

    @api.model
    def _get_record(self, section, record_id):
        if not is_record_id(record_id):
            raise ValidationError(self.env._("Invalid element."))
        record = self._get_model(section).browse(record_id).exists()
        if not record:
            raise UserError(self.env._("This element no longer exists."))
        record.check_access('read')
        return record

    @api.model
    def _section_domain(self, section, topic_id):
        domain = []
        if section in ('chats', 'tickets') and not self._is_consultant():
            domain.append(('user_id', '=', self.env.uid))
        elif section == 'chats':
            # A consultant manages all of them in the backend; here, their own
            domain.append(('user_id', '=', self.env.uid))
        elif section == 'tickets':
            domain += ['|', ('user_id', '=', self.env.uid), ('consultant_id', '=', self.env.uid)]
        if is_record_id(topic_id):
            domain.append(('topic_id', '=', topic_id))
        return domain

    @api.model
    def _get_used_topics(self):
        """ The topics with something the user can open: the filter shows only those, not the
        whole list of departure (a topic per category of applications). """
        topic_ids = set()
        for section, model in SECTION_MODELS.items():
            domain = [('topic_id', '!=', False), *self._section_domain(section, False)]
            topic_ids.update(topic.id for [topic] in self.env[model]._read_group(domain, ['topic_id']))
        return self.env['support.topic'].search([('id', 'in', list(topic_ids))])

    @api.model
    def _recent_data(self, res_model=None):
        return [{
            'id': recent.id,
            'name': recent.name,
            'section': RECENT_MODELS[recent.res_model],
            'res_id': recent.res_id,
            'date': fields.Datetime.to_string(recent.date),
        } for recent in self.env['support.recent']._get_recent(res_model)]

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------

    @api.model
    def get_screen_data(self):
        self = self._user_lang()
        user = self.env.user
        customer = user.partner_id.commercial_partner_id
        return {
            # The customer of a portal user; the company for the consultants
            'customer': customer.name if user.share else self.env.company.name,
            'is_consultant': self._is_consultant(),
            'is_portal': user.share,
            'topics': [{'id': topic.id, 'name': topic.name} for topic in self._get_used_topics()],
            'recent': self._recent_data(),
        }

    @api.model
    def get_recent(self, section=None):
        self = self._user_lang()
        res_model = SECTION_MODELS.get(section) if section else None
        return self._recent_data(res_model if res_model in RECENT_MODELS else None)

    @api.model
    def get_items(self, section, topic_id=False, archived=False):
        """ The elements of a section, filtered by topic (False: all): the ones in progress,
        or the ones archived by the user if ``archived``. """
        self = self._user_lang()
        Model = self._get_model(section)
        domain = self._section_domain(section, topic_id)
        Progress = self.env['support.progress']
        if section in PROGRESS_SECTIONS:
            operator = 'in' if archived else 'not in'
            domain.append(('id', operator, Progress._archived_ids(Model._name)))
        records = Model.search(domain, limit=ITEM_LIMIT)
        progress_by_id = Progress._by_record(Model._name, records.ids) if section in PROGRESS_SECTIONS else {}
        items = []
        is_consultant = self._is_consultant()
        # Grades of the user in each exam, the last one first
        scores_by_exam = defaultdict(list)
        if section == 'exams':
            for attempt in self.env['support.exam.attempt'].search([
                ('exam_id', 'in', records.ids), ('user_id', '=', self.env.uid),
            ]):
                scores_by_exam[attempt.exam_id.id].append(attempt.score)
        for record in records:
            item = {'id': record.id, 'name': record.display_name}
            if 'topic_id' in record:
                item['topic'] = record.topic_id.name or False
            if is_consultant:
                item['customer'] = record.sudo().partner_id.name or False
            if 'state' in record:
                item['state'] = record.state
            if section in ('videos', 'podcasts', 'exams'):
                item['description'] = record.description or ''
            if section in PROGRESS_SECTIONS:
                item.update(self._progress_data(progress_by_id.get(record.id)))
            if section == 'exams':
                scores = scores_by_exam[record.id]
                item.update({
                    'question_count': record.question_count,
                    'attempt_count': len(scores),
                    'last_score': scores[0] if scores else False,
                    'best_score': max(scores) if scores else False,
                })
            elif section == 'chats':
                item['date'] = fields.Datetime.to_string(record.last_date)
            elif section == 'tickets':
                item.update({
                    'state_name': dict(record._fields['state']._description_selection(self.env))[record.state],
                    'date': fields.Datetime.to_string(record.create_date),
                    'consultant': record.sudo().consultant_id.name or False,
                })
            items.append(item)
        return items

    @api.model
    def open_item(self, section, record_id):
        """ The detail of an element, remembered among the recent ones of the user. """
        self = self._user_lang()
        record = self._get_record(section, record_id)
        if record._name in RECENT_MODELS:
            self.env['support.recent']._remember(record)
        detail = {
            'id': record.id,
            'name': record.display_name,
            'section': section,
            'topic': record.topic_id.name or False,
        }
        if 'state' in record._fields and section != 'tickets':
            detail.update({
                'state': record.state,
                'can_validate': self._is_consultant(),
            })
        if section in PROGRESS_SECTIONS:
            detail.update(self._progress_data(self.env['support.progress']._get(record)))
        method = getattr(self, f'_detail_{section}', None)
        if method:
            detail.update(method(record))
        return detail

    @api.model
    def _progress_data(self, progress):
        return {
            'archived': bool(progress and progress.archived),
            'position': progress.position if progress else 0.0,
            'duration': progress.duration if progress else 0.0,
        }

    @api.model
    def _detail_cards(self, card):
        return {'question': card.question or '', 'answer': card.answer or ''}

    @api.model
    def _detail_exams(self, exam):
        # Without the right options: they are given after answering
        return {
            'description': exam.description or '',
            'questions': [{
                'id': question.id,
                'name': question.name,
                'multiple': question.multiple,
                'options': [{'id': option.id, 'name': option.name} for option in question.option_ids],
            } for question in exam.question_ids],
        }

    @api.model
    def _media_detail(self, media):
        return {
            'description': media.description or '',
            'url': media.url or False,
            'file_url': f'/web/content/{media._name}/{media.id}/file' if media.file else False,
            'file_name': media.file_name or False,
        }

    @api.model
    def _detail_videos(self, video):
        return self._media_detail(video)

    @api.model
    def _detail_podcasts(self, podcast):
        return self._media_detail(podcast)

    @api.model
    def _detail_chats(self, chat):
        return {'messages': self._messages_data(chat.message_ids)}

    @api.model
    def _detail_tickets(self, ticket):
        return {
            'state': ticket.state,
            'state_name': dict(ticket._fields['state']._description_selection(self.env))[ticket.state],
            'description': ticket.description or '',
            'consultant': ticket.sudo().consultant_id.name or False,
            'date': fields.Datetime.to_string(ticket.create_date),
            'comments': self._ticket_comments(ticket),
        }

    @api.model
    def _ticket_comments(self, ticket):
        """ The conversation of a ticket seen by its customer: comments, not internal notes. """
        messages = ticket.sudo().message_ids.filtered(
            lambda message: message.message_type == 'comment' and not message.subtype_id.internal
        ).sorted(lambda message: (message.date, message.id))
        return [{
            'id': message.id,
            'author': message.author_id.name or '',
            'mine': message.author_id == self.env.user.partner_id,
            'body': message.body or '',
            'date': fields.Datetime.to_string(message.date),
        } for message in messages]

    @api.model
    def _messages_data(self, messages):
        return [{
            'id': message.id,
            'role': message.role,
            'body': message.body,
            'date': fields.Datetime.to_string(message.date),
        } for message in messages]

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    @api.model
    def set_state(self, section, record_id, state):
        """ Validate (or back to draft) an element from the screen: consultants only. """
        self = self._user_lang()
        if section not in ('cards', 'exams', 'videos', 'podcasts') or state not in ('draft', 'validated'):
            raise ValidationError(self.env._("Invalid operation."))
        record = self._get_record(section, record_id)
        if state == 'validated':
            record.action_validate()
        else:
            record.action_draft()
        return record.state

    @api.model
    def set_archived(self, section, record_id, archived):
        """ Archive an element for the user (it isn't offered any more) or bring it back to
        "In progress". """
        self = self._user_lang()
        if section not in PROGRESS_SECTIONS or not isinstance(archived, bool):
            raise ValidationError(self.env._("Invalid operation."))
        record = self._get_record(section, record_id)
        return self.env['support.progress']._set_archived(record, archived).archived

    @api.model
    def save_position(self, section, record_id, position, duration=0):
        """ Save where the user stopped a video or an audio, to go on from there. """
        self = self._user_lang()
        if section not in MEDIA_SECTIONS or not is_number(position) or not is_number(duration):
            raise ValidationError(self.env._("Invalid operation."))
        record = self._get_record(section, record_id)
        progress = self.env['support.progress']._set_position(record, position, duration)
        return {'position': progress.position, 'duration': progress.duration}

    @api.model
    def submit_exam(self, exam_id, option_ids):
        """ Save an attempt with the options chosen and return its grade and the correction. """
        self = self._user_lang()
        exam = self._get_record('exams', exam_id)
        if not isinstance(option_ids, list) or not all(is_record_id(option) for option in option_ids):
            raise ValidationError(self.env._("Invalid answers."))
        attempt = self.env['support.exam.attempt'].create({
            'exam_id': exam.id,
            'user_id': self.env.uid,
            'option_ids': [fields.Command.set(option_ids)],
        })
        chosen = set(option_ids)
        correction = []
        for question in exam.sudo().question_ids:
            right = set(question.option_ids.filtered('is_correct').ids)
            correction.append({
                'id': question.id,
                'right': bool(right) and chosen & set(question.option_ids.ids) == right,
                'option_ids': sorted(right),
            })
        return {
            'score': attempt.score,
            'right_count': attempt.right_count,
            'question_count': attempt.question_count,
            'questions': correction,
        }

    @api.model
    def post_chat_message(self, chat_id, body, topic_id=False):
        """ Write on a conversation (a new one if ``chat_id`` is False). """
        self = self._user_lang()
        Chat = self.env['support.chat']
        if chat_id:
            chat = self._get_record('chats', chat_id)
        else:
            chat = Chat.create({'topic_id': topic_id if is_record_id(topic_id) else False})
            self.env['support.recent']._remember(chat)
        chat.action_post_message(body)
        return {
            'id': chat.id,
            'name': chat.name,
            'messages': self._messages_data(chat.message_ids),
        }

    @api.model
    def create_ticket(self, name, description='', topic_id=False):
        self = self._user_lang()
        name = (name or '').strip()
        if not name:
            raise UserError(self.env._("Write the subject of the ticket."))
        if len(name) > MAX_TICKET_NAME or len(description or '') > MAX_TICKET_DESCRIPTION:
            raise UserError(self.env._("The text is too long."))
        ticket = self.env['support.ticket'].create({
            'name': name,
            # Plain text written on the screen: escaped, with its line breaks
            'description': plaintext2html(description) if (description or '').strip() else False,
            'topic_id': topic_id if is_record_id(topic_id) else False,
        })
        return ticket.id

    @api.model
    def post_ticket_message(self, ticket_id, body):
        """ Write on the conversation of a ticket (as a comment of the user). """
        self = self._user_lang()
        ticket = self._get_record('tickets', ticket_id)
        body = (body or '').strip()
        if not body:
            raise UserError(self.env._("Write a message."))
        if len(body) > MAX_TICKET_DESCRIPTION:
            raise UserError(self.env._("The text is too long."))
        # The user may read the ticket; the post is done as them, with the rights of the system
        ticket.sudo().message_post(
            body=plaintext2html(body),
            author_id=self.env.user.partner_id.id,
            message_type='comment',
            subtype_xmlid='mail.mt_comment',
        )
        return self._ticket_comments(ticket)
