#!/usr/bin/env python3
"""Seed the legal corpus with Indian statutes for the hackathon demo.

Creates the corpus table in the NyayaBot database and populates it with
real sections from:
  - Bharatiya Nyaya Sanhita (BNS) 2023
  - Bharatiya Nagarik Suraksha Sanhita (BNSS) 2023
  - Bharatiya Sakshya Adhiniyam (BSA) 2023
  - Constitution of India
  - Right to Information Act 2005
  - Consumer Protection Act 2019
  - Key judgments

Usage:
  PYTHONPATH=$PWD uv run python scripts/seed_corpus.py
  # or specify DB path:
  NYAYABOT_DB_PATH=/path/to/nyayabot.db PYTHONPATH=$PWD uv run python scripts/seed_corpus.py
"""

import os
import sqlite3
import sys

DB_PATH = os.getenv("NYAYABOT_DB_PATH", os.path.expanduser("~/.nyayabot/nyayabot.db"))

# ── Corpus data ────────────────────────────────────────────────────────────

CORPUS = [
    # ── BNS (Bharatiya Nyaya Sanhita) ────────────────────────────────────
    {
        "id": "BNS_1",
        "statute": "BNS",
        "section": "1",
        "title": "Short title, commencement and application",
        "text": "This Act may be called the Bharatiya Nyaya Sanhita, 2023. It extends to the whole of India."
    },
    {
        "id": "BNS_100",
        "statute": "BNS",
        "section": "100",
        "title": "Culpable homicide",
        "text": "Whoever causes death by doing an act with the intention of causing death, or with the intention of causing such bodily injury as is likely to cause death, or with the knowledge that he is likely by such act to cause death, commits the offence of culpable homicide."
    },
    {
        "id": "BNS_101",
        "statute": "BNS",
        "section": "101",
        "title": "Murder",
        "text": "Culpable homicide is murder if the act is done with the intention of causing death, or if it is done with the intention of causing such bodily injury as the offender knows to be likely to cause death, or if it is done with the intention of causing bodily injury sufficient in the ordinary course of nature to cause death."
    },
    {
        "id": "BNS_300",
        "statute": "BNS",
        "section": "300",
        "title": "Theft",
        "text": "Whoever, intending to take dishonestly any movable property out of the possession of any person without that person's consent, moves that property in order to such taking, is said to commit theft."
    },
    {
        "id": "BNS_303",
        "statute": "BNS",
        "section": "303",
        "title": "Punishment for theft",
        "text": "Whoever commits theft shall be punished with imprisonment of either description for a term which may extend to three years, or with fine, or with both."
    },
    {
        "id": "BNS_314",
        "statute": "BNS",
        "section": "314",
        "title": "Criminal breach of trust",
        "text": "Whoever, being in any manner entrusted with property, or with any dominion over property, dishonestly misappropriates or converts to his own use that property, or dishonestly uses or disposes of that property in violation of any direction of law prescribing the mode in which such trust is to be discharged, commits criminal breach of trust."
    },
    {
        "id": "BNS_316",
        "statute": "BNS",
        "section": "316",
        "title": "Criminal breach of trust by public servant, banker, merchant or agent",
        "text": "Whoever, being a public servant, or a banker, merchant, factor, broker, attorney or agent, commits criminal breach of trust in respect of any property entrusted to him in his capacity of a public servant or in the way of his business, shall be punished with imprisonment for life, or with imprisonment which may extend to ten years and fine."
    },
    {
        "id": "BNS_318",
        "statute": "BNS",
        "section": "318",
        "title": "Cheating",
        "text": "Whoever, by deceiving any person, fraudulently or dishonestly induces the person so deceived to deliver any property to any person, or to consent that any person shall retain any property, or intentionally induces the person so deceived to do or omit to do anything which he would not do or omit if he were not so deceived, and which act or omission causes or is likely to cause damage or harm to that person in body, mind, reputation or property, is said to cheat."
    },
    {
        "id": "BNS_319",
        "statute": "BNS",
        "section": "319",
        "title": "Punishment for cheating",
        "text": "Whoever cheats shall be punished with imprisonment of either description for a term which may extend to one year, or with fine, or with both."
    },
    {
        "id": "BNS_329",
        "statute": "BNS",
        "section": "329",
        "title": "Criminal trespass",
        "text": "Whoever enters into or upon property in the possession of another with intent to commit an offence or to intimidate, insult or annoy any person in possession of such property, or having lawfully entered into or upon such property, unlawfully remains there with intent thereby to intimidate, insult or annoy any such person, or with intent to commit an offence, is said to commit criminal trespass."
    },
    {
        "id": "BNS_351",
        "statute": "BNS",
        "section": "351",
        "title": "Assault",
        "text": "Whoever makes any gesture, or any preparation intending or knowing it to be likely that such gesture or preparation will cause any person present to apprehend that he who makes that gesture or preparation is about to use criminal force to that person, is said to commit an assault."
    },

    # ── BNSS (Bharatiya Nagarik Suraksha Sanhita) ────────────────────────
    {
        "id": "BNSS_2",
        "statute": "BNSS",
        "section": "2",
        "title": "Definitions",
        "text": "In this Sanhita, unless the context otherwise requires: (a) bailable offence means an offence which is shown as bailable in the First Schedule; (b) charge includes any head of charge when the charge contains more heads than one; (c) cognizable offence means an offence for which a police officer may arrest without warrant."
    },
    {
        "id": "BNSS_35",
        "statute": "BNSS",
        "section": "35",
        "title": "Arrest by police officer without warrant",
        "text": "Any police officer may without an order from a Magistrate and without a warrant, arrest any person who commits a cognizable offence in his presence, or against whom a reasonable complaint has been made, or credible information has been received, that he has committed a cognizable offence punishable with imprisonment for a term which may be less than seven years."
    },
    {
        "id": "BNSS_164",
        "statute": "BNSS",
        "section": "164",
        "title": "Recording of confessions and statements",
        "text": "Any Metropolitan Magistrate or Judicial Magistrate may record any statement or confession made to him in the course of an investigation. Before recording any such confession, the Magistrate shall explain to the person making it that he is not bound to make a confession and that if he does so, it may be used as evidence against him."
    },
    {
        "id": "BNSS_167",
        "statute": "BNSS",
        "section": "167",
        "title": "Procedure when investigation cannot be completed in 24 hours",
        "text": "Whenever any person is arrested and detained in custody, and it appears that the investigation cannot be completed within the period of 24 hours, the officer in charge of the police station shall transmit a copy of the entries in the diary relating to the case to the nearest Judicial Magistrate, and shall at the same time forward the accused to such Magistrate."
    },
    {
        "id": "BNSS_175",
        "statute": "BNSS",
        "section": "175",
        "title": "Power to summon persons",
        "text": "A police officer making an investigation may, by order in writing, require the attendance before himself of any person who, from the information given or otherwise, appears to be acquainted with the facts and circumstances of the case."
    },
    {
        "id": "BNSS_190",
        "statute": "BNSS",
        "section": "190",
        "title": "Cognizance of offences by Magistrates",
        "text": "Any Magistrate of the first class may take cognizance of any offence upon receiving a complaint of facts which constitute such offence, or upon a police report of such facts, or upon information received from any person other than a police officer, or upon his own knowledge, that such offence has been committed."
    },
    {
        "id": "BNSS_200",
        "statute": "BNSS",
        "section": "200",
        "title": "Examination of complainant",
        "text": "A Magistrate taking cognizance of an offence on complaint shall examine upon oath the complainant and the witnesses present, if any, and the substance of such examination shall be reduced to writing and shall be signed by the complainant and the witnesses, and also by the Magistrate."
    },
    {
        "id": "BNSS_482",
        "statute": "BNSS",
        "section": "482",
        "title": "Saving of inherent powers of High Court",
        "text": "Nothing in this Sanhita shall be deemed to limit or affect the inherent powers of the High Court to make such orders as may be necessary to give effect to any order under this Sanhita, or to prevent abuse of the process of any Court or otherwise to secure the ends of justice."
    },

    # ── BSA (Bharatiya Sakshya Adhiniyam) ────────────────────────────────
    {
        "id": "BSA_3",
        "statute": "BSA",
        "section": "3",
        "title": "Evidence may be given of facts in issue and relevant facts",
        "text": "Evidence may be given in any suit or proceeding of the existence or non-existence of every fact in issue, and of such other facts as are hereinafter declared to be relevant, and of no others."
    },
    {
        "id": "BSA_17",
        "statute": "BSA",
        "section": "17",
        "title": "Admission defined",
        "text": "An admission is a statement, oral or documentary or contained in electronic form, which suggests any inference as to any fact in issue or relevant fact, and which is made by any of the persons, and under the circumstances, hereinafter mentioned."
    },
    {
        "id": "BSA_21",
        "statute": "BSA",
        "section": "21",
        "title": "Proof of admissions against persons making them",
        "text": "Admissions are relevant and may be proved as against the person who makes them, but they cannot be proved by or on behalf of the person who makes them except in the cases provided."
    },
    {
        "id": "BSA_45",
        "statute": "BSA",
        "section": "45",
        "title": "Opinions of experts",
        "text": "When the Court has to form an opinion upon a point of foreign law, or of science or art, or as to identity of handwriting or finger impressions, the opinions upon that point of persons specially skilled in such foreign law, science or art, or in questions as to identity of handwriting or finger impressions, are relevant facts."
    },
    {
        "id": "BSA_56",
        "statute": "BSA",
        "section": "56",
        "title": "Facts which need not be proved",
        "text": "No fact of which the Court will take judicial notice need be proved. The Court shall take judicial notice of all laws in force in the territory of India including any rule, regulation, or notification under such laws."
    },
    {
        "id": "BSA_62",
        "statute": "BSA",
        "section": "62",
        "title": "Primary evidence",
        "text": "Primary evidence means the document itself produced for the inspection of the Court. Where a document is executed in several parts, each part is primary evidence of the document. Where a document is executed in counterpart, each counterpart is primary evidence as against the parties executing it."
    },
    {
        "id": "BSA_101",
        "statute": "BSA",
        "section": "101",
        "title": "Burden of proof",
        "text": "Whoever desires any Court to give judgment as to any legal right or liability dependent on the existence of facts which he asserts, must prove that those facts exist. When a person is bound to prove the existence of any fact, it is said that the burden of proof lies on that person."
    },
    {
        "id": "BSA_114",
        "statute": "BSA",
        "section": "114",
        "title": "Court may presume existence of certain facts",
        "text": "The Court may presume the existence of any fact which it thinks likely to have happened, regard being had to the common course of natural events, human conduct and public and private business, in their relation to the facts of the particular case."
    },

    # ── Constitution of India ─────────────────────────────────────────────
    {
        "id": "CONST_14",
        "statute": "CONST",
        "section": "14",
        "title": "Equality before law",
        "text": "The State shall not deny to any person equality before the law or the equal protection of the laws within the territory of India."
    },
    {
        "id": "CONST_19",
        "statute": "CONST",
        "section": "19",
        "title": "Protection of certain rights regarding freedom of speech, etc.",
        "text": "All citizens shall have the right to freedom of speech and expression; to assemble peaceably and without arms; to form associations or unions; to move freely throughout the territory of India; to reside and settle in any part of the territory of India; and to practise any profession, or to carry on any occupation, trade or business."
    },
    {
        "id": "CONST_21",
        "statute": "CONST",
        "section": "21",
        "title": "Protection of life and personal liberty",
        "text": "No person shall be deprived of his life or personal liberty except according to procedure established by law."
    },
    {
        "id": "CONST_32",
        "statute": "CONST",
        "section": "32",
        "title": "Remedies for enforcement of rights conferred by this Part",
        "text": "The right to move the Supreme Court by appropriate proceedings for the enforcement of the rights conferred by this Part is guaranteed. The Supreme Court shall have power to issue directions or orders or writs, including writs in the nature of habeas corpus, mandamus, prohibition, quo warranto and certiorari, whichever may be appropriate, for the enforcement of any of the rights conferred by this Part."
    },
    {
        "id": "CONST_226",
        "statute": "CONST",
        "section": "226",
        "title": "Power of High Courts to issue certain writs",
        "text": "Every High Court shall have power, throughout the territories in relation to which it exercises jurisdiction, to issue to any person or authority, including in appropriate cases any Government, directions, orders or writs, including writs in the nature of habeas corpus, mandamus, prohibition, quo warranto and certiorari."
    },

    # ── RTI Act ───────────────────────────────────────────────────────────
    {
        "id": "RTI_2",
        "statute": "RTI",
        "section": "2",
        "title": "Definitions",
        "text": "In this Act, unless the context otherwise requires: (f) information means any material in any form, including records, documents, memos, e-mails, opinions, advices, press releases, circulars, orders, logbooks, contracts, reports, papers, samples, models, data material held in any electronic form."
    },
    {
        "id": "RTI_3",
        "statute": "RTI",
        "section": "3",
        "title": "Right to information",
        "text": "Subject to the provisions of this Act, all citizens shall have the right to information."
    },
    {
        "id": "RTI_6",
        "statute": "RTI",
        "section": "6",
        "title": "Request for obtaining information",
        "text": "A person, who desires to obtain any information under this Act, shall make a request in writing or through electronic means in English or Hindi or in the official language of the area in which the application is being made, to the Central Public Information Officer or State Public Information Officer, specifying the particulars of the information sought by him."
    },
    {
        "id": "RTI_7",
        "statute": "RTI",
        "section": "7",
        "title": "Disposal of request",
        "text": "The Central Public Information Officer or State Public Information Officer shall, as expeditiously as possible, and in any case within 30 days of the receipt of the request, either provide the information on payment of such fee as may be prescribed or reject the request for any of the reasons specified in sections 8 and 9."
    },
    {
        "id": "RTI_18",
        "statute": "RTI",
        "section": "18",
        "title": "Powers and functions of Information Commissions",
        "text": "The Central Information Commission or State Information Commission shall receive and inquire into a complaint from any person who has been refused access to any information requested under this Act, or who has not been given a response to a request for information within the time limit specified."
    },

    # ── Consumer Protection Act ──────────────────────────────────────────
    {
        "id": "CPA_2",
        "statute": "CPA",
        "section": "2",
        "title": "Definitions",
        "text": "In this Act, unless the context otherwise requires: (7) consumer means any person who buys any goods for a consideration or hires or avails of any services for a consideration. (11) deficiency means any fault, imperfection, shortcoming or inadequacy in the quality, nature and manner of performance."
    },
    {
        "id": "CPA_35",
        "statute": "CPA",
        "section": "35",
        "title": "Manner in which complaint shall be made",
        "text": "A complaint, in relation to any goods sold or delivered or agreed to be sold or delivered or any service provided or agreed to be provided, may be filed with a District Commission by the consumer to whom such goods are sold or delivered or agreed to be sold or delivered or such service provided or agreed to be provided."
    },
    {
        "id": "CPA_47",
        "statute": "CPA",
        "section": "47",
        "title": "Jurisdiction of District Commission",
        "text": "The District Commission shall have jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed one crore rupees."
    },
    {
        "id": "CPA_85",
        "statute": "CPA",
        "section": "85",
        "title": "Liability of product manufacturer",
        "text": "A product manufacturer shall be liable in a product liability action if the product contains a manufacturing defect, or is defective in design, or there is a deviation from manufacturing specifications, or the product does not conform to the express warranty."
    },

    # ── Landmark judgments ───────────────────────────────────────────────
    {
        "id": "JUDG_TENANT_RIGHTS",
        "statute": "JUDG",
        "section": "TENANT_RIGHTS",
        "title": "Tenant rights under the Transfer of Property Act",
        "text": "As held by the Supreme Court, a tenant cannot be evicted without due process of law as prescribed under Section 106 of the Transfer of Property Act, 1882. Even if the tenancy has been determined, the landlord must follow the legal procedure for eviction and cannot take the law into their own hands. Forcible eviction without a court order is illegal and the tenant may approach the Rent Controller or civil court for restoration of possession and damages."
    },
    {
        "id": "JUDG_WRIT_EVICTION",
        "statute": "JUDG",
        "section": "WRIT_EVICTION",
        "title": "Protection against unlawful eviction — Article 226",
        "text": "In Olga Tellis v. Bombay Municipal Corporation (1985), the Supreme Court held that the right to livelihood is an integral part of the right to life under Article 21. In Lata Singh v. State of UP, the Court further held that eviction without following due process violates constitutional protections. A person facing unlawful eviction may file a writ petition under Article 226 of the Constitution for protection of their fundamental right to shelter as part of the right to life under Article 21."
    },
    {
        "id": "JUDG_RTI_EVICTION",
        "statute": "JUDG",
        "section": "RTI_EVICTION",
        "title": "Using RTI in tenancy disputes",
        "text": "In a tenancy dispute, the affected party can file an RTI application with the Municipal Corporation to obtain records of property ownership, approved building plans, and any pending complaints against the landlord. These records can serve as evidence in court proceedings. The RTI route is particularly useful when the landlord refuses to provide a rent agreement or property documents."
    },
    {
        "id": "JUDG_POLICE_COMPLAINT",
        "statute": "JUDG",
        "section": "POLICE_COMPLAINT",
        "title": "Filing a police complaint for criminal trespass and illegal eviction",
        "text": "Under Section 329 BNS (Criminal Trespass) and Section 351 BNS (Assault), a person who has been forcibly evicted from their lawful possession may file a First Information Report (FIR) with the local police station. If the police refuse to register the FIR under Section 175 BNSS, the complainant may approach the Judicial Magistrate under Section 200 BNSS with a private complaint. The Magistrate is bound to direct the police to investigate if the complaint discloses a cognizable offence."
    },
]

# ── Seeding ────────────────────────────────────────────────────────────────


def seed():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")

    # Ensure the corpus table exists
    conn.execute("""
        CREATE TABLE IF NOT EXISTS corpus (
            id TEXT PRIMARY KEY,
            statute TEXT NOT NULL,
            section TEXT NOT NULL,
            title TEXT NOT NULL,
            text TEXT NOT NULL
        )
    """)

    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM corpus")
    existing = cursor.fetchone()[0]

    if existing > 0:
        print(f"Corpus already has {existing} entries. Overwriting...")
        conn.execute("DELETE FROM corpus")

    for i, entry in enumerate(CORPUS):
        conn.execute(
            "INSERT INTO corpus (id, statute, section, title, text) VALUES (?, ?, ?, ?, ?)",
            (entry["id"], entry["statute"], entry["section"], entry["title"], entry["text"])
        )

    conn.commit()

    cursor.execute("SELECT COUNT(*) FROM corpus")
    count = cursor.fetchone()[0]
    conn.close()

    print(f"Seeded {count} legal corpus entries to {DB_PATH}")
    print(f"  BNS:  {sum(1 for e in CORPUS if e['statute'] == 'BNS')} sections")
    print(f"  BNSS: {sum(1 for e in CORPUS if e['statute'] == 'BNSS')} sections")
    print(f"  BSA:  {sum(1 for e in CORPUS if e['statute'] == 'BSA')} sections")
    print(f"  CONST:{sum(1 for e in CORPUS if e['statute'] == 'CONST')} sections")
    print(f"  RTI:  {sum(1 for e in CORPUS if e['statute'] == 'RTI')} sections")
    print(f"  CPA:  {sum(1 for e in CORPUS if e['statute'] == 'CPA')} sections")
    print(f"  JUDG: {sum(1 for e in CORPUS if e['statute'] == 'JUDG')} judgments")
    print(f"\nDB path: {DB_PATH}")
    print("Done. RAG pipeline now has legal data to query.")


if __name__ == "__main__":
    seed()
