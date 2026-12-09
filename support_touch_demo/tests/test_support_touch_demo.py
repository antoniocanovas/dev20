from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestSupportTouchDemo(TransactionCase):
    """ The demo loads as described in the README: a customer that validates by itself, another
    one with its content in draft, their portal users and what each one sees. """

    def test_demo_data(self):
        customer_a = self.env.ref('support_touch_demo.customer_a')
        customer_b = self.env.ref('support_touch_demo.customer_b')
        self.assertTrue(customer_a.support_auto_validate)
        self.assertFalse(customer_b.support_auto_validate)
        for model, count in (('support.card', None), ('support.exam', 1), ('support.video', 2), ('support.podcast', 1),
                             ('support.glossary', 2), ('support.chat', 1), ('support.ticket', 2)):
            for customer in customer_a | customer_b:
                with self.subTest(model=model, customer=customer.name):
                    records = self.env[model].search([('partner_id', '=', customer.id)])
                    if count:
                        self.assertEqual(len(records), count)
                    else:
                        self.assertGreaterEqual(len(records), 3)
        exam_a = self.env.ref('support_touch_demo.a_exam_1')
        self.assertEqual(len(exam_a.question_ids), 5)
        self.assertEqual(exam_a.state, 'validated')
        self.assertEqual(self.env.ref('support_touch_demo.b_exam_1').state, 'draft')
        tickets_a = self.env['support.ticket'].search([('partner_id', '=', customer_a.id)])
        self.assertEqual(set(tickets_a.mapped('state')), {'new', 'in_progress'})

    def test_demo_users(self):
        client_a = self.env.ref('support_touch_demo.user_client_a')
        client_b = self.env.ref('support_touch_demo.user_client_b')
        consultant = self.env.ref('support_touch_demo.user_consultant')
        self.assertTrue(client_a.share and client_b.share)
        self.assertFalse(consultant.share)
        Touch = self.env['support.touch']
        cards_a = Touch.with_user(client_a).get_items('cards')
        self.assertTrue(cards_a)
        self.assertTrue(all(card['state'] == 'validated' for card in cards_a))
        # The content of B is in draft: its user sees only the common one until the consultant
        # validates it
        common = self.env.ref('support_touch_demo.common_card_1')
        self.assertEqual([c['id'] for c in Touch.with_user(client_b).get_items('cards')], [common.id])
        self.assertIn(common.id, [c['id'] for c in cards_a])
        card = self.env.ref('support_touch_demo.b_card_1')
        card.with_user(consultant).action_validate()
        self.assertEqual({c['id'] for c in Touch.with_user(client_b).get_items('cards')}, {common.id, card.id})
        self.assertEqual(len(Touch.with_user(client_a).get_items('chats')), 1)
        self.assertEqual(len(Touch.with_user(client_b).get_items('tickets')), 2)
