"""Ligne de commande : python -m reclamia "message" --sender email@example.com [--channel email]"""
import argparse
import json

from .graph import process_complaint


def main():
    p = argparse.ArgumentParser(description="Traiter une réclamation client avec ReclamIA")
    p.add_argument("message")
    p.add_argument("--sender", required=True)
    p.add_argument("--channel", default="email", choices=["email", "chat", "formulaire", "whatsapp"])
    p.add_argument("--json", action="store_true", help="sortie JSON complète")
    a = p.parse_args()
    o = process_complaint(a.message, a.sender, a.channel)
    if a.json:
        print(json.dumps({k: o[k] for k in ("ticket_id", "status", "triage", "decision", "reply", "trace")}, ensure_ascii=False, indent=2, default=str))
    else:
        for t in o["trace"]:
            print(f"{t['étape']:<28} {t['durée_ms']:>7.1f} ms  [{t['mode']}]  {t['résumé']}")
        print(f"\nStatut : {o['status']}  (ticket {o['ticket_id']})\n\n{o['reply']}")


if __name__ == "__main__":
    main()
