from psycopg2 import IntegrityError

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger

USER_GROUP = 'support_touch.group_support_user'
CONSULTANT_GROUP = 'support_touch.group_support_consultant'


def portal_user(env, login, customer, **kwargs):
    """ A portal user of ``customer``, as given by "Grant portal access". """
    user = new_test_user(env, login=login, groups='base.group_portal', **kwargs)
    user.partner_id.parent_id = customer
    return user


class SupportTouchCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Isolated from the content already in the database (support_touch_demo, for instance)
        for model in ('support.card', 'support.exam', 'support.video', 'support.podcast', 'support.glossary',
                      'support.topic', 'support.chat', 'support.ticket'):
            cls.env[model].search([]).active = False
        Partner = cls.env['res.partner']
        cls.customer_a = Partner.create({'name': 'Customer A', 'is_company': True, 'support_auto_validate': True})
        cls.customer_b = Partner.create({'name': 'Customer B', 'is_company': True, 'support_auto_validate': False})
        cls.user_a = portal_user(cls.env, 'support_user_a', cls.customer_a)
        cls.user_a2 = portal_user(cls.env, 'support_user_a2', cls.customer_a)
        cls.user_b = portal_user(cls.env, 'support_user_b', cls.customer_b)
        cls.consultant = new_test_user(cls.env, login='support_consultant', groups=CONSULTANT_GROUP)
        cls.topic = cls.env['support.topic'].create({'name': 'Sales', 'category_id': cls.env.ref('base.module_category_sales').id})
        Card = cls.env['support.card']
        cls.card_a = Card.create({
            'name': 'Confirm a quotation', 'topic_id': cls.topic.id, 'partner_id': cls.customer_a.id,
            'question': '<p>How is a quotation confirmed?</p>', 'answer': '<p>With the Confirm button.</p>',
        })
        cls.card_b = Card.create({
            'name': 'Cancel a quotation', 'topic_id': cls.topic.id, 'partner_id': cls.customer_b.id,
            'question': '<p>How is a quotation cancelled?</p>', 'answer': '<p>With the Cancel button.</p>',
        })
        cls.exam = cls.env['support.exam'].create({
            'name': 'Sales basics',
            'topic_id': cls.topic.id,
            'partner_id': cls.customer_a.id,
            'question_ids': [
                Command.create({'name': 'Single', 'sequence': 1, 'option_ids': [
                    Command.create({'name': 'Right', 'is_correct': True}),
                    Command.create({'name': 'Wrong'}),
                ]}),
                Command.create({'name': 'Multiple', 'sequence': 2, 'option_ids': [
                    Command.create({'name': 'Right 1', 'is_correct': True}),
                    Command.create({'name': 'Right 2', 'is_correct': True}),
                    Command.create({'name': 'Wrong'}),
                ]}),
            ],
        })
        cls.q_single, cls.q_multiple = cls.exam.question_ids.sorted('sequence')
        cls.single_right, cls.single_wrong = cls.q_single.option_ids
        cls.multi_right1, cls.multi_right2, cls.multi_wrong = cls.q_multiple.option_ids
        cls.Touch = cls.env['support.touch']

    def refresh_access(self):
        """ Odoo 20 keeps the read access in the transaction; a new request starts without it. """
        self.env.transaction.invalidate_access_cache()


@tagged('post_install', '-at_install')
class TestSupportValidation(SupportTouchCommon):

    def test_state_on_create_by_customer(self):
        """ New content is validated if its customer validates automatically, a draft otherwise
        (also the common content, of no customer). """
        self.assertEqual(self.card_a.state, 'validated')
        self.assertEqual(self.card_b.state, 'draft')
        self.assertEqual(self.exam.state, 'validated')
        common = self.env['support.card'].create({'name': 'Common', 'question': 'Q', 'answer': 'A'})
        self.assertEqual(common.state, 'draft')
        # A contact of the customer counts as the customer
        contact = self.env['res.partner'].create({'name': 'Somebody', 'parent_id': self.customer_a.id})
        video = self.env['support.video'].create({'name': 'Video', 'url': 'https://example.com/v', 'partner_id': contact.id})
        self.assertEqual(video.state, 'validated')
        podcast = self.env['support.podcast'].create({
            'name': 'Podcast', 'url': 'https://example.com/p.mp3', 'partner_id': self.customer_b.id,
        })
        self.assertEqual(podcast.state, 'draft')
        # Changing the setting changes the new content only
        self.customer_b.support_auto_validate = True
        card = self.env['support.card'].create({'name': 'New', 'question': 'Q', 'answer': 'A', 'partner_id': self.customer_b.id})
        self.assertEqual(card.state, 'validated')
        self.assertEqual(self.card_b.state, 'draft')

    def test_copy_follows_customer(self):
        self.card_a.action_draft()
        self.assertEqual(self.card_a.copy().state, 'validated')
        self.card_b.action_validate()
        self.assertEqual(self.card_b.copy().state, 'draft')

    def test_validate_consultant_only(self):
        self.card_b.with_user(self.consultant).action_validate()
        self.assertEqual(self.card_b.state, 'validated')
        self.card_b.with_user(self.consultant).action_draft()
        self.assertEqual(self.card_b.state, 'draft')
        with self.assertRaises(AccessError):
            self.card_a.with_user(self.user_a).action_draft()
        with self.assertRaises(AccessError):
            self.card_a.with_user(self.user_a).write({'state': 'draft'})
        # And from the screen
        self.assertEqual(self.Touch.with_user(self.consultant).set_state('cards', self.card_b.id, 'validated'), 'validated')
        with self.assertRaises(AccessError):
            self.Touch.with_user(self.user_a).set_state('cards', self.card_a.id, 'draft')

    def test_user_sees_validated_only(self):
        card_a2 = self.env['support.card'].create({
            'name': 'Draft one', 'question': 'Q', 'answer': 'A', 'state': 'draft', 'partner_id': self.customer_a.id,
        })
        Card = self.env['support.card'].with_user(self.user_a)
        self.assertEqual(Card.search([]), self.card_a)
        with self.assertRaises(AccessError):
            card_a2.with_user(self.user_a).read(['name'])
        card_a2.with_user(self.consultant).action_validate()
        self.refresh_access()
        self.assertEqual(Card.search([]), self.card_a | card_a2)
        # The consultant sees the drafts of every customer
        self.assertIn(self.card_b, self.env['support.card'].with_user(self.consultant).search([]))

    def test_exam_needs_questions_to_validate(self):
        exam = self.env['support.exam'].create({'name': 'Empty', 'partner_id': self.customer_b.id})
        self.assertEqual(exam.state, 'draft')
        with self.assertRaises(UserError):
            exam.with_user(self.consultant).action_validate()
        exam.question_ids = [Command.create({'name': 'Q', 'option_ids': [
            Command.create({'name': 'A'}), Command.create({'name': 'B'}),
        ]})]
        with self.assertRaises(UserError):
            exam.with_user(self.consultant).action_validate()
        exam.question_ids.option_ids[0].is_correct = True
        exam.with_user(self.consultant).action_validate()
        self.assertEqual(exam.state, 'validated')


@tagged('post_install', '-at_install')
class TestSupportExam(SupportTouchCommon):

    def _attempt(self, options, user=None):
        return self.env['support.exam.attempt'].with_user(user or self.user_a).create({
            'exam_id': self.exam.id,
            'option_ids': [Command.set(options.ids)],
        })

    def test_score(self):
        everything_right = self._attempt(self.single_right | self.multi_right1 | self.multi_right2)
        self.assertEqual((everything_right.right_count, everything_right.question_count), (2, 2))
        self.assertEqual(everything_right.score, 100.0)
        # The multiple question needs all the right options and no wrong one
        self.assertEqual(self._attempt(self.single_right | self.multi_right1).score, 50.0)
        extra = self._attempt(self.single_right | self.multi_right1 | self.multi_right2 | self.multi_wrong)
        self.assertEqual(extra.score, 50.0)
        self.assertEqual(self._attempt(self.single_wrong).score, 0.0)
        self.assertEqual(self._attempt(self.env['support.exam.option']).score, 0.0)
        self.assertTrue(self.q_multiple.multiple)
        self.assertFalse(self.q_single.multiple)

    def test_repeat_and_keep_score(self):
        first = self._attempt(self.single_wrong)
        second = self._attempt(self.single_right | self.multi_right1 | self.multi_right2)
        self.assertEqual(self.exam.attempt_count, 2)
        self.assertEqual((first.score, second.score), (0.0, 100.0))
        # The grade is the one of the time of the attempt
        self.single_wrong.is_correct = True
        self.single_right.is_correct = False
        self.assertEqual(first.score, 0.0)

    def test_submit_from_screen(self):
        Touch = self.Touch.with_user(self.user_a)
        detail = Touch.open_item('exams', self.exam.id)
        self.assertEqual(len(detail['questions']), 2)
        self.assertNotIn('is_correct', detail['questions'][0]['options'][0])
        result = Touch.submit_exam(self.exam.id, (self.single_right | self.multi_right1).ids)
        self.assertEqual(result['score'], 50.0)
        self.assertEqual([q['right'] for q in result['questions']], [True, False])
        self.assertEqual(result['questions'][1]['option_ids'], sorted((self.multi_right1 | self.multi_right2).ids))
        items = Touch.get_items('exams')
        self.assertEqual(items[0]['attempt_count'], 1)
        self.assertEqual(items[0]['best_score'], 50.0)

    def test_user_cannot_read_solution(self):
        with self.assertRaises(AccessError):
            self.single_right.with_user(self.user_a).read(['is_correct'])
        self.assertTrue(self.single_right.with_user(self.consultant).is_correct)

    def test_attempts_own_only(self):
        attempt = self._attempt(self.single_right)
        with self.assertRaises(AccessError):
            attempt.with_user(self.user_a2).read(['score'])
        with self.assertRaises(AccessError):
            attempt.with_user(self.user_a).write({'option_ids': [Command.set(self.single_wrong.ids)]})
        # Not for somebody else
        with self.assertRaises(AccessError):
            self.env['support.exam.attempt'].with_user(self.user_a).create({
                'exam_id': self.exam.id, 'user_id': self.user_a2.id,
            })
        # Nor an exam of another customer, nor one they can't see any more
        with self.assertRaises(AccessError):
            self._attempt(self.env['support.exam.option'], user=self.user_b)
        self.exam.with_user(self.consultant).action_draft()
        self.refresh_access()
        with self.assertRaises(AccessError):
            self._attempt(self.single_right)
        self.assertEqual(attempt.with_user(self.consultant).score, 50.0)


@tagged('post_install', '-at_install')
class TestSupportRecent(SupportTouchCommon):

    def test_single_row_by_user_and_element(self):
        Touch = self.Touch.with_user(self.user_a)
        Recent = self.env['support.recent'].with_user(self.user_a)
        Touch.open_item('cards', self.card_a.id)
        recent = Recent.search([])
        self.assertEqual(len(recent), 1)
        recent.date = '2020-01-01 00:00:00'
        Touch.open_item('cards', self.card_a.id)
        self.assertEqual(Recent.search([]), recent)
        self.assertGreater(recent.date.year, 2020)
        # Another user has their own
        self.Touch.with_user(self.user_a2).open_item('cards', self.card_a.id)
        self.assertEqual(self.env['support.recent'].search_count([('res_model', '=', 'support.card'), ('res_id', '=', self.card_a.id)]), 2)
        self.assertEqual(Recent.search([]), recent)
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError):
            self.env['support.recent'].create({
                'user_id': self.user_a.id, 'res_model': 'support.card', 'res_id': self.card_a.id, 'name': 'Twice',
            })

    def test_recent_list(self):
        Touch = self.Touch.with_user(self.user_a)
        cards = self.env['support.card'].create([
            {'name': f'Card {i}', 'question': 'Q', 'answer': 'A', 'partner_id': self.customer_a.id} for i in range(12)
        ])
        for card in cards:
            Touch.open_item('cards', card.id)
        Touch.open_item('exams', self.exam.id)
        recent = Touch.get_recent()
        self.assertEqual(len(recent), 10)
        self.assertEqual(recent[0]['section'], 'exams')
        self.assertEqual([r['section'] for r in Touch.get_recent('exams')], ['exams'])
        # What the user can't open any more is not offered
        self.exam.with_user(self.consultant).action_draft()
        self.refresh_access()
        self.assertNotIn('exams', [r['section'] for r in Touch.get_recent()])
        self.assertEqual(Touch.get_screen_data()['recent'][0]['res_id'], cards[-1].id)


@tagged('post_install', '-at_install')
class TestSupportSecurity(SupportTouchCommon):

    def test_portal_users_are_support_users(self):
        self.assertTrue(self.user_a.has_group(USER_GROUP))
        self.assertTrue(self.user_a.share)
        self.assertFalse(self.consultant.share)
        self.assertFalse(self.consultant.has_group(USER_GROUP))
        data = self.Touch.with_user(self.user_a).get_screen_data()
        self.assertEqual(data['customer'], 'Customer A')
        self.assertTrue(data['is_portal'])
        self.assertFalse(data['is_consultant'])
        self.assertTrue(self.Touch.with_user(self.consultant).get_screen_data()['is_consultant'])

    def test_multi_customer(self):
        """ Each customer sees the content common to all and their own, never another's. """
        common = self.env['support.card'].create({'name': 'Common', 'question': 'Q', 'answer': 'A', 'state': 'validated'})
        self.card_b.action_validate()
        self.assertEqual(self.env['support.card'].with_user(self.user_a).search([]), self.card_a | common)
        self.assertEqual(self.env['support.card'].with_user(self.user_b).search([]), self.card_b | common)
        with self.assertRaises(AccessError):
            self.card_b.with_user(self.user_a).read(['name'])
        with self.assertRaises(AccessError):
            self.Touch.with_user(self.user_a).open_item('cards', self.card_b.id)
        # The exam of A: its questions and options neither
        with self.assertRaises(AccessError):
            self.q_single.with_user(self.user_b).read(['name'])
        with self.assertRaises(AccessError):
            self.single_wrong.with_user(self.user_b).read(['name'])
        # The glossary is of each customer
        glossary_a = self.env['support.glossary'].create({'term': 'Albarán', 'meaning': 'Delivery', 'partner_id': self.customer_a.id})
        glossary_b = self.env['support.glossary'].create({'term': 'Albarán', 'meaning': 'Delivery note', 'partner_id': self.customer_b.id})
        self.assertEqual(self.env['support.glossary'].with_user(self.user_a).search([]), glossary_a)
        self.assertEqual(self.env['support.glossary'].with_user(self.user_b).search([]), glossary_b)
        # The consultant sees every customer, and their name on the screen
        self.assertEqual(self.env['support.card'].with_user(self.consultant).search([]), self.card_a | self.card_b | common)
        customers = {item['name']: item['customer'] for item in self.Touch.with_user(self.consultant).get_items('cards')}
        self.assertEqual(customers, {'Confirm a quotation': 'Customer A', 'Cancel a quotation': 'Customer B', 'Common': False})
        self.assertNotIn('customer', self.Touch.with_user(self.user_a).get_items('cards')[0])

    def test_multi_company(self):
        company_2 = self.env['res.company'].create({'name': 'Second company'})
        card_2 = self.env['support.card'].with_company(company_2).create({
            'name': 'Other company', 'question': 'Q', 'answer': 'A', 'state': 'validated',
        }).with_env(self.env)
        self.assertNotIn(card_2, self.env['support.card'].with_user(self.user_a).search([]))
        self.consultant.company_ids = [Command.link(company_2.id)]
        Card = self.env['support.card'].with_user(self.consultant)
        self.assertNotIn(card_2, Card.with_context(allowed_company_ids=self.env.company.ids).search([]))
        self.assertIn(card_2, Card.with_context(allowed_company_ids=(self.env.company | company_2).ids).search([]))

    def test_user_permissions(self):
        env_a = self.env(user=self.user_a)
        for model in ('support.card', 'support.exam', 'support.video', 'support.podcast', 'support.topic', 'support.glossary'):
            with self.subTest(model=model), self.assertRaises(AccessError):
                env_a[model].check_access('create')
        # Chats: own only, with the reply of the system
        Touch = self.Touch.with_user(self.user_a)
        chat = Touch.post_chat_message(False, 'How do I invoice?', self.topic.id)
        self.assertEqual([m['role'] for m in chat['messages']], ['user', 'system'])
        self.assertEqual(chat['name'], 'How do I invoice?')
        record = self.env['support.chat'].browse(chat['id'])
        self.assertEqual((record.user_id, record.partner_id, record.topic_id), (self.user_a, self.customer_a, self.topic))
        self.assertIn('placeholder', record.message_ids[1].body)
        with self.assertRaises(AccessError):
            record.with_user(self.user_a2).read(['name'])
        with self.assertRaises(AccessError):
            record.message_ids.with_user(self.user_a2).read(['body'])
        with self.assertRaises(AccessError):
            Touch.with_user(self.user_a2).post_chat_message(record.id, 'Hello')
        # The user doesn't write the messages of the system
        with self.assertRaises(AccessError):
            self.env['support.chat.message'].with_user(self.user_a).create({'chat_id': record.id, 'role': 'system', 'body': 'x'})
        Touch.post_chat_message(record.id, 'And a credit note?')
        self.assertEqual(len(record.message_ids), 4)
        self.assertEqual(record.name, 'How do I invoice?')
        self.assertEqual(Touch.get_items('chats')[0]['id'], record.id)
        self.assertFalse(Touch.with_user(self.user_a2).get_items('chats'))

    def test_tickets(self):
        Touch = self.Touch.with_user(self.user_a)
        ticket_id = Touch.create_ticket('Cannot confirm', 'It fails\nwith an error')
        ticket = self.env['support.ticket'].browse(ticket_id)
        self.assertEqual((ticket.user_id, ticket.partner_id, ticket.state), (self.user_a, self.customer_a, 'new'))
        self.assertIn('<br', str(ticket.description))
        with self.assertRaises(AccessError):
            ticket.with_user(self.user_a).write({'state': 'closed'})
        with self.assertRaises(AccessError):
            ticket.with_user(self.user_a2).read(['name'])
        with self.assertRaises(AccessError):
            Touch.with_user(self.user_a2).post_ticket_message(ticket.id, 'Not mine')
        # The conversation: comments of the user and of the consultant, not the internal notes
        comments = Touch.post_ticket_message(ticket.id, 'More details')
        self.assertEqual([(c['body'], c['mine']) for c in comments], [('<p>More details</p>', True)])
        ticket.with_user(self.consultant).message_post(body='Looking at it', message_type='comment', subtype_xmlid='mail.mt_comment')
        ticket.with_user(self.consultant).message_post(body='Internal', message_type='comment', subtype_xmlid='mail.mt_note')
        detail = Touch.open_item('tickets', ticket.id)
        self.assertEqual([c['body'] for c in detail['comments']], ['<p>More details</p>', '<p>Looking at it</p>'])
        self.assertFalse(detail['comments'][1]['mine'])
        # The consultant attends it
        ticket.with_user(self.consultant).write({'consultant_id': self.consultant.id})
        ticket.with_user(self.consultant).action_close()
        self.assertEqual(ticket.state, 'closed')
        self.assertEqual(Touch.get_items('tickets')[0]['consultant'], self.consultant.name)
        self.assertEqual([t['id'] for t in self.Touch.with_user(self.consultant).get_items('tickets')], [ticket.id])

    def test_consultant_manages_all(self):
        env_c = self.env(user=self.consultant)
        for model in ('support.card', 'support.exam', 'support.exam.question', 'support.exam.option', 'support.video',
                      'support.podcast', 'support.topic', 'support.glossary', 'support.chat', 'support.ticket',
                      'support.exam.attempt'):
            with self.subTest(model=model):
                for operation in ('read', 'write', 'create', 'unlink'):
                    self.assertTrue(env_c[model].has_access(operation), f'{model} {operation}')
        chat = self.env['support.chat'].with_user(self.user_a).create({'name': 'Mine'})
        self.assertIn(chat, env_c['support.chat'].search([]))
        card = env_c['support.card'].create({'name': 'By consultant', 'question': 'Q', 'answer': 'A', 'partner_id': self.customer_b.id})
        self.assertEqual(card.state, 'draft')

    def test_screen_items_and_topics(self):
        topic_other = self.env['support.topic'].create({'name': 'Purchase'})
        self.env['support.video'].create({
            'name': 'Purchase video', 'url': 'https://youtu.be/abcdefghijk', 'topic_id': topic_other.id, 'partner_id': self.customer_a.id,
        })
        self.env['support.video'].create({
            'name': 'Sales video', 'url': 'https://youtu.be/abcdefghijk', 'topic_id': self.topic.id, 'partner_id': self.customer_a.id,
        })
        Touch = self.Touch.with_user(self.user_a)
        self.assertEqual(len(Touch.get_items('videos')), 2)
        self.assertEqual([v['name'] for v in Touch.get_items('videos', self.topic.id)], ['Sales video'])
        # The filter shows only the topics with something the user can open
        topics = [t['id'] for t in Touch.get_screen_data()['topics']]
        self.assertEqual(set(topics), {self.topic.id, topic_other.id})
        unused = self.env['support.topic'].create({'name': 'Unused'})
        card_b_topic = self.env['support.topic'].create({'name': 'Only B'})
        self.card_b.write({'topic_id': card_b_topic.id, 'state': 'validated'})
        topics = [t['id'] for t in Touch.get_screen_data()['topics']]
        self.assertNotIn(unused.id, topics)
        self.assertNotIn(card_b_topic.id, topics)
        self.assertIn(card_b_topic.id, [t['id'] for t in self.Touch.with_user(self.user_b).get_screen_data()['topics']])
        detail = Touch.open_item('cards', self.card_a.id)
        self.assertIn('Confirm', str(detail['answer']))
        self.assertFalse(detail['can_validate'])


@tagged('post_install', '-at_install')
class TestSupportProgress(SupportTouchCommon):

    def test_archive_by_user(self):
        """ An element archived by a user isn't offered to them any more (in progress, nor
        among the recent ones), until they bring it back; the other users still see it. """
        Touch = self.Touch.with_user(self.user_a)
        card_a2 = self.env['support.card'].create({'name': 'Second', 'question': 'Q', 'answer': 'A', 'partner_id': self.customer_a.id})
        ids = lambda items: [item['id'] for item in items]
        self.assertEqual(ids(Touch.get_items('cards')), [self.card_a.id, card_a2.id])
        self.assertFalse(Touch.get_items('cards', False, True))
        Touch.open_item('cards', self.card_a.id)
        self.assertTrue(Touch.set_archived('cards', self.card_a.id, True))
        self.assertEqual(ids(Touch.get_items('cards')), [card_a2.id])
        self.assertEqual(ids(Touch.get_items('cards', False, True)), [self.card_a.id])
        self.assertTrue(Touch.open_item('cards', self.card_a.id)['archived'])
        self.assertNotIn(self.card_a.id, [r['res_id'] for r in Touch.get_recent()])
        # Another user of the customer is not affected
        self.assertEqual(ids(self.Touch.with_user(self.user_a2).get_items('cards')), [self.card_a.id, card_a2.id])
        # Back to "In progress"
        self.assertFalse(Touch.set_archived('cards', self.card_a.id, False))
        self.assertEqual(ids(Touch.get_items('cards')), [self.card_a.id, card_a2.id])
        self.assertIn(self.card_a.id, [r['res_id'] for r in Touch.get_recent()])
        # One row per user and element
        self.assertEqual(self.env['support.progress'].search_count([('res_model', '=', 'support.card'), ('res_id', '=', self.card_a.id)]), 1)

    def test_archive_other_sections(self):
        Touch = self.Touch.with_user(self.user_a)
        chat = Touch.post_chat_message(False, 'Hello')
        video = self.env['support.video'].create({'name': 'Video', 'url': 'https://example.com/v.mp4', 'partner_id': self.customer_a.id})
        for section, record_id in (('chats', chat['id']), ('exams', self.exam.id), ('videos', video.id)):
            with self.subTest(section=section):
                Touch.set_archived(section, record_id, True)
                self.assertNotIn(record_id, [item['id'] for item in Touch.get_items(section)])
                self.assertIn(record_id, [item['id'] for item in Touch.get_items(section, False, True)])
        # Tickets have their own state; nor elements the user can't see
        ticket_id = Touch.create_ticket('A ticket')
        with self.assertRaises(ValidationError):
            Touch.set_archived('tickets', ticket_id, True)
        with self.assertRaises(AccessError):
            Touch.set_archived('cards', self.card_b.id, True)

    def test_media_position(self):
        Touch = self.Touch.with_user(self.user_a)
        podcast = self.env['support.podcast'].create({'name': 'Podcast', 'url': 'https://example.com/p.mp3', 'partner_id': self.customer_a.id})
        self.assertEqual(Touch.open_item('podcasts', podcast.id)['position'], 0.0)
        self.assertEqual(Touch.save_position('podcasts', podcast.id, 125.5, 600), {'position': 125.5, 'duration': 600.0})
        detail = Touch.open_item('podcasts', podcast.id)
        self.assertEqual((detail['position'], detail['duration']), (125.5, 600.0))
        self.assertEqual(Touch.get_items('podcasts')[0]['position'], 125.5)
        # Each user has their own; archiving keeps it
        self.assertEqual(self.Touch.with_user(self.user_a2).open_item('podcasts', podcast.id)['position'], 0.0)
        Touch.set_archived('podcasts', podcast.id, True)
        self.assertEqual(Touch.get_items('podcasts', False, True)[0]['position'], 125.5)
        # Bounded, and only numbers of videos and podcasts
        self.assertEqual(Touch.save_position('podcasts', podcast.id, -3)['position'], 0.0)
        with self.assertRaises(ValidationError):
            Touch.save_position('podcasts', podcast.id, '10')
        with self.assertRaises(ValidationError):
            Touch.save_position('cards', self.card_a.id, 10)
        # The progress of a user is theirs
        progress = self.env['support.progress'].search([('user_id', '=', self.user_a.id)])
        with self.assertRaises(AccessError):
            progress.with_user(self.user_a2).read(['position'])
        self.assertTrue(progress.with_user(self.consultant).read(['position']))


@tagged('post_install', '-at_install')
class TestSupportTopics(TransactionCase):

    def test_topics_of_departure(self):
        """ A topic per category of the applications of Community and Enterprise, linked to
        its category of modules, created as Odoo does if the modules aren't there. """
        from odoo.addons.support_touch.models.support_topic import SUPPORT_TOPIC_CATEGORIES
        for xmlid, path in SUPPORT_TOPIC_CATEGORIES.items():
            with self.subTest(topic=xmlid):
                # The external id Odoo gives to the category of that path (some of base have
                # another name or parent, as Accounting/Accounting, named "Invoicing")
                category_xmlid = 'base.module_category_' + '_'.join(
                    part.lower().replace('&', 'and').replace(' ', '_') for part in path.split('/')
                )
                self.assertEqual(self.env.ref(f'support_touch.{xmlid}').category_id, self.env.ref(category_xmlid))
        self.assertEqual(self.env.ref('support_touch.topic_sales').category_id, self.env.ref('base.module_category_sales_sales'))
        # An Enterprise one, with the external id Odoo would give it
        plm = self.env.ref('base.module_category_supply_chain_product_lifecycle_management_(plm)')
        self.assertEqual(self.env.ref('support_touch.topic_plm').category_id, plm)
        # Linking again changes nothing
        count = self.env['ir.module.category'].search_count([])
        self.env['support.topic']._link_module_categories()
        self.assertEqual(self.env['ir.module.category'].search_count([]), count)


@tagged('post_install', '-at_install')
class TestSupportPortal(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        customer = cls.env['res.partner'].create({'name': 'Portal customer', 'is_company': True})
        cls.portal = portal_user(cls.env, 'support_portal', customer, password='support_portal')
        new_test_user(cls.env, login='support_internal', password='support_internal', groups='base.group_user')

    def test_portal_page(self):
        self.authenticate('support_portal', 'support_portal')
        response = self.url_open('/my/soporte')
        self.assertEqual(response.status_code, 200)
        self.assertIn('support_touch.screen', response.text)
        # The card of the portal home
        self.assertIn('/my/soporte', self.url_open('/my').text)

    def test_page_not_for_other_users(self):
        self.authenticate('support_internal', 'support_internal')
        self.assertEqual(self.url_open('/my/soporte').status_code, 404)
