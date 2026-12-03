"""Tests hors ligne : Gmail et Claude sont simulés, aucune clé n'est nécessaire.

Lancer : python -m unittest discover tests
"""
import base64
import email
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tri_mails  # noqa: E402


def b64(texte: str) -> str:
    return base64.urlsafe_b64encode(texte.encode()).decode()


CONFIG = {
    "presentation": "Agence test.",
    "signature": "Karol",
    "categories": {"Prospect": "demande", "Newsletter": "pub", "Autre": "reste"},
    "sans_reponse": ["Newsletter"],
    "requete": "in:inbox is:unread",
    "max_mails": 10,
    "modele": "claude-opus-5-5",
}

MAILS = {
    "m1": {
        "id": "m1", "threadId": "t1", "labelIds": ["INBOX", "UNREAD"],
        "payload": {
            "mimeType": "multipart/alternative",
            "headers": [
                {"name": "From", "value": "Julie <julie@exemple.fr>"},
                {"name": "To", "value": "moi@exemple.fr"},
                {"name": "Subject", "value": "Demande de devis"},
                {"name": "Message-ID", "value": "<abc@exemple.fr>"},
            ],
            "parts": [
                {"mimeType": "text/plain", "body": {"data": b64("Bonjour, combien pour un chatbot ?")}},
                {"mimeType": "text/html", "body": {"data": b64("<p>Bonjour</p>")}},
            ],
        },
    },
    "m2": {
        "id": "m2", "threadId": "t2", "labelIds": ["INBOX", "UNREAD"],
        "payload": {
            "mimeType": "text/html",
            "headers": [
                {"name": "From", "value": "noreply@boutique.com"},
                {"name": "Subject", "value": "Promo"},
                {"name": "List-Unsubscribe", "value": "<mailto:x>"},
            ],
            "body": {"data": b64("<style>x{}</style><p>-50&nbsp;% !</p>")},
        },
    },
    "m3": {  # déjà traité : doit être sauté
        "id": "m3", "threadId": "t3", "labelIds": ["INBOX", "L_TRAITE"],
        "payload": {"headers": [], "body": {}},
    },
}


class FauxGmail:
    def __init__(self):
        self.modifs, self.brouillons, self.libelles_crees = [], [], []
        self.libelles = [{"id": "INBOX", "name": "INBOX"}, {"id": "L_TRAITE", "name": "IA/Traité"}]

    def users(self):
        return self

    # labels
    def labels(self):
        outer = self

        class L:
            def list(self, userId):
                return SimpleNamespace(execute=lambda: {"labels": outer.libelles})

            def create(self, userId, body):
                nid = f"L_{len(outer.libelles)}"
                outer.libelles.append({"id": nid, "name": body["name"]})
                outer.libelles_crees.append(body["name"])
                return SimpleNamespace(execute=lambda: {"id": nid})
        return L()

    def messages(self):
        outer = self

        class M:
            def list(self, userId, q, maxResults, pageToken=None):
                return SimpleNamespace(execute=lambda: {"messages": [{"id": i} for i in MAILS]})

            def get(self, userId, id, format):
                return SimpleNamespace(execute=lambda: MAILS[id])

            def modify(self, userId, id, body):
                outer.modifs.append((id, body["addLabelIds"]))
                return SimpleNamespace(execute=lambda: {})
        return M()

    def drafts(self):
        outer = self

        class D:
            def create(self, userId, body):
                outer.brouillons.append(body["message"])
                return SimpleNamespace(execute=lambda: {"id": "d1"})
        return D()


def fausse_reponse(contenu: dict):
    return SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text=json.dumps(contenu, ensure_ascii=False))],
    )


class FauxClaude:
    def __init__(self):
        self.appels = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.appels.append(kw)
        texte = kw["messages"][0]["content"]
        if "Promo" in texte:
            return fausse_reponse({"categorie": "Newsletter", "priorite": "basse", "resume": "Pub.",
                                   "besoin_reponse": True, "brouillon": "ne doit pas partir"})
        return fausse_reponse({"categorie": "Prospect", "priorite": "haute", "resume": "Demande de devis.",
                               "besoin_reponse": True, "brouillon": "Bonjour Julie,\n[À COMPLÉTER : prix]\nKarol"})


class Tests(unittest.TestCase):
    def lancer(self, *argv):
        gmail, claude = FauxGmail(), FauxClaude()
        with mock.patch.object(tri_mails, "charger_config", return_value=CONFIG), \
             mock.patch.object(tri_mails, "connexion_gmail", return_value=gmail), \
             mock.patch.object(tri_mails.anthropic, "Anthropic", return_value=claude), \
             mock.patch.object(sys, "argv", ["tri_mails.py", *argv]):
            tri_mails.main()
        return gmail, claude

    def test_tri_et_brouillon(self):
        gmail, claude = self.lancer()
        self.assertEqual(len(claude.appels), 2)  # m3 déjà traité, sauté
        ids_modifies = [m[0] for m in gmail.modifs]
        self.assertEqual(ids_modifies, ["m1", "m2"])
        self.assertIn("IMPORTANT", gmail.modifs[0][1])
        self.assertIn("IA/Prospect", gmail.libelles_crees)
        # Un seul brouillon : la newsletter n'en reçoit pas.
        self.assertEqual(len(gmail.brouillons), 1)
        brouillon = gmail.brouillons[0]
        self.assertEqual(brouillon["threadId"], "t1")
        msg = email.message_from_bytes(base64.urlsafe_b64decode(brouillon["raw"]))
        self.assertEqual(msg["Subject"], "Re: Demande de devis")
        self.assertEqual(msg["In-Reply-To"], "<abc@exemple.fr>")
        self.assertIn("Julie", msg.get_payload(decode=True).decode())

    def test_mode_essai_ne_modifie_rien(self):
        gmail, claude = self.lancer("--essai")
        self.assertEqual(len(claude.appels), 2)
        self.assertEqual(gmail.modifs, [])
        self.assertEqual(gmail.brouillons, [])
        self.assertEqual(gmail.libelles_crees, [])

    def test_extraction_html(self):
        texte = tri_mails.extraire_corps(MAILS["m2"]["payload"])
        self.assertIn("-50", texte)
        self.assertNotIn("x{}", texte)

    def test_requete_claude(self):
        _, claude = self.lancer("--essai")
        appel = claude.appels[0]
        self.assertEqual(appel["model"], "claude-opus-5-5")
        self.assertEqual(appel["fallbacks"], "default")
        schema = appel["output_config"]["format"]["schema"]
        self.assertEqual(schema["properties"]["categorie"]["enum"], ["Prospect", "Newsletter", "Autre"])
        self.assertIn("<mail>", appel["messages"][0]["content"])


if __name__ == "__main__":
    unittest.main()
