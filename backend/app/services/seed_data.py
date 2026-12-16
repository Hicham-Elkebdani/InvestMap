import os
import json
import uuid
import shutil
from pathlib import Path
from sqlalchemy.orm import Session
from app.database import SessionLocal, init_db
from app.models.user import User, Preferences, Verification
from app.models.project import Project
from app.models.version import ProjectVersion
from app.models.document import Document
from app.models.passage import Passage
from app.models.assistant_turn import AssistantTurn
from app.models.selection import Selection
from app.models.notification import Notification
from app.models.reel import Reel
from app.models.authorization import InvestorAuthorization
from app.models.contact_request import ContactRequest, Message
from app.models.audit_log import AuditLog
from app.services.pdf_generator import generate_smartdrop_pdf
from app.config import settings

def seed_database(force_reset: bool = False):
    if settings.INVESTMAP_SUPABASE or not settings.DATABASE_URL.startswith("sqlite"):
        raise RuntimeError("Réinitialisation réservée à la démonstration SQLite locale.")
    init_db()
    db: Session = SessionLocal()

    try:
        if force_reset:
            # Nettoyer les tables
            db.query(Notification).delete()
            db.query(Selection).delete()
            db.query(AssistantTurn).delete()
            db.query(AuditLog).delete()
            db.query(Message).delete()
            db.query(ContactRequest).delete()
            db.query(InvestorAuthorization).delete()
            db.query(Passage).delete()
            db.query(Document).delete()
            db.query(Reel).delete()
            db.query(ProjectVersion).delete()
            db.query(Project).delete()
            db.query(Verification).delete()
            db.query(Preferences).delete()
            db.query(User).delete()
            db.commit()

        # Vérifier si déjà initialisé
        admin_user = db.query(User).filter(User.email == "admin@investmap.ma").first()
        if admin_user and not force_reset:
            return

        # ==========================================
        # 1. UTILISATEURS DE TEST (Section 9)
        # ==========================================
        porteur = User(
            id="usr-porteur-smartdrop-001",
            email="porteur@investmap.ma",
            full_name="Amine El Fassi",
            role="porteur",
            investor_status="none",
            organization="SmartDrop AgriTech Maroc",
            bio="Ingénieur agronome diplômé de l'IAV Hassan II et Montpellier, profil MRE de retour au Maroc.",
            is_mre=True
        )

        investisseur = User(
            id="usr-investor-paris-002",
            email="investisseur@investmap.ma",
            full_name="Karim Tazi",
            role="investisseur",
            investor_status="validated",
            organization="Atlas Diaspora Angels Network (Paris / Casablanca)",
            bio="Investisseur business angel MRE accompagnant les startups marocaines à fort impact.",
            is_mre=True
        )

        investisseur_pending = User(
            id="usr-investor-pending-003",
            email="investisseur_pending@investmap.ma",
            full_name="Mehdi Alami",
            role="investisseur",
            investor_status="pending",
            organization="Maghreb Private Capital",
            bio="Investisseur institutionnel en cours de vérification KYC.",
            is_mre=False
        )

        admin = User(
            id="usr-admin-investmap-004",
            email="admin@investmap.ma",
            full_name="Sofia Benjelloun",
            role="admin",
            investor_status="none",
            organization="InvestMap Régulation Maroc",
            bio="Administratrice et modératrice principale de la plateforme InvestMap.",
            is_mre=False
        )

        db.add_all([porteur, investisseur, investisseur_pending, admin])
        db.commit()

        # ==========================================
        # 2. GÉNÉRATION DES FICHIERS DE DÉMO
        # ==========================================
        doc_dir = settings.DATA_PATH / "documents"
        video_dir = settings.DATA_PATH / "videos"
        doc_dir.mkdir(parents=True, exist_ok=True)
        video_dir.mkdir(parents=True, exist_ok=True)

        smartdrop_pdf_path = doc_dir / "business_plan_smartdrop.pdf"
        generate_smartdrop_pdf(smartdrop_pdf_path)

        # Copier également dans le dossier de stockage servi
        storage_doc_path = settings.STORAGE_PATH / "documents" / "business_plan_smartdrop.pdf"
        storage_doc_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(smartdrop_pdf_path, storage_doc_path)

        # Génération des vidéos démo (uniquement si inexistantes pour accélération)
        smartdrop_mp4_path = settings.STORAGE_PATH / "reels" / "smartdrop_reel.mp4"
        argania_mp4_path = settings.STORAGE_PATH / "reels" / "argania_reel.mp4"
        
        if not smartdrop_mp4_path.exists() or not argania_mp4_path.exists():
            try:
                from app.services.video_generator import generate_pitch_video
                if not smartdrop_mp4_path.exists():
                    generate_pitch_video(
                        output_path=smartdrop_mp4_path,
                        project_title="SmartDrop",
                        tagline="Irrigation intelligente autonome et capteurs solaires pour l'agriculture marocaine.",
                        region="Fès-Meknès",
                        sector="AgriTech",
                        amount_dh="800 000 DH",
                        primary_color=(5, 150, 105)
                    )
                if not argania_mp4_path.exists():
                    generate_pitch_video(
                        output_path=argania_mp4_path,
                        project_title="Argania Bio",
                        tagline="Coopératives durables et extraction bio d'huile d'argan certifiée pour l'export.",
                        region="Souss-Massa",
                        sector="GreenTech",
                        amount_dh="1 200 000 DH",
                        primary_color=(15, 118, 110)
                    )
            except Exception as e:
                # Fallback si OpenCV indisponible temporairement : créer des fichiers placeholders MP4
                smartdrop_mp4_path.parent.mkdir(parents=True, exist_ok=True)
                if not smartdrop_mp4_path.exists():
                    with open(smartdrop_mp4_path, "wb") as f:
                        f.write(b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isomiso2mp41")
                if not argania_mp4_path.exists():
                    with open(argania_mp4_path, "wb") as f:
                        f.write(b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isomiso2mp41")

        # ==========================================
        # 3. PROJET SMARTDROP (PUBLIÉ)
        # ==========================================
        p_smartdrop_id = "proj-smartdrop-fes-001"
        v_smartdrop_id = "ver-smartdrop-v1-001"
        doc_smartdrop_id = "doc-smartdrop-bp-001"

        proj_smartdrop = Project(
            id=p_smartdrop_id,
            title="SmartDrop — Irrigation Connectée & IA",
            slug="smartdrop-fes-meknes",
            sector="AgriTech",
            region="Fès-Meknès",
            city="Fès (Bassin du Saïss)",
            stage="MVP Validé",
            target_amount_dh=800000.0,
            image_url="/images/projects/smartdrop.jpg",
            reliability_score="98/100",
            cri_label="Fiche Publiée & Validée CRI",
            status="published",
            owner_id=porteur.id,
            current_version_id=v_smartdrop_id
        )
        db.add(proj_smartdrop)

        # Faits extraits
        smartdrop_facts = {
            "name": {"value": "SmartDrop", "source_page": 1},
            "activity": {"value": "Système d'irrigation intelligente alimenté par l'énergie solaire et des capteurs IoT d'humidité du sol.", "source_page": 2},
            "sector": {"value": "AgriTech", "source_page": 1},
            "region": {"value": "Fès-Meknès", "source_page": 1},
            "team": {"value": "Amine El Fassi (CEO, profil MRE ex-IrriSys France) et Youssef Bennani (CTO, ex-INPT spécialiste IoT).", "source_page": 4},
            "stage": {"value": "Prototype / MVP validé en conditions réelles", "source_page": 1},
            "target_amount_dh": {"value": 800000.0, "source_page": 3}
        }

        ver_smartdrop = ProjectVersion(
            id=v_smartdrop_id,
            project_id=p_smartdrop_id,
            version_number=1,
            summary="SmartDrop développe un système d'irrigation intelligente à capteurs solaires dans le bassin du Saïss (Fès-Meknès), réduisant la consommation d'eau agricole de 40%.",
            detailed_description=(
                "SmartDrop répond à l'urgence hydrique marocaine grâce à une solution clé en main combinant sondes tensiométriques LoRaWAN "
                "et électrovannes solaires autonomes. Les pilotes menés sur 12 hectares d'oliviers et maraîchage ont prouvé 40% d'économie d'eau. "
                "La levée de 800 000 DH finance l'industrialisation des stations et le déploiement de 50 exploitations clientes."
            ),
            team_description="Amine El Fassi (CEO, agronome, profil MRE) & Youssef Bennani (CTO, IoT INPT).",
            target_amount_dh=800000.0,
            stage="Prototype / MVP",
            currency="DH",
            extracted_facts=json.dumps(smartdrop_facts, ensure_ascii=False),
            missing_fields=json.dumps([], ensure_ascii=False),
            clarification_questions=json.dumps([], ensure_ascii=False),
            status="published"
        )
        db.add(ver_smartdrop)

        doc_smartdrop = Document(
            id=doc_smartdrop_id,
            project_id=p_smartdrop_id,
            version_id=v_smartdrop_id,
            file_name="business_plan_smartdrop.pdf",
            file_path=str(storage_doc_path),
            file_size_bytes=os.path.getsize(storage_doc_path) if storage_doc_path.exists() else 250000,
            mime_type="application/pdf",
            page_count=4,
            processing_status="completed"
        )
        db.add(doc_smartdrop)

        # Passages indexés avec numéros de page exacts
        passages_data = [
            (1, "Page 1 - Couverture et Résumé", "SmartDrop Maroc : Système d'irrigation intelligente et autonome pour l'AgriTech marocaine dans la région Fès-Meknès (Bassin du Saïss)."),
            (2, "Page 2 - Solution Technique", "Solution technique et efficacité hydrique : Capteurs IoT d'humidité de sol multi-profondeurs, station centrale autonome solaire et économie d'eau mesurée de 40% sur parcelles d'oliviers."),
            (3, "Page 3 - Besoin de Financement", "Besoin de financement et levée de fonds : SmartDrop recherche un montant de 800 000 DH alloué à 45% pour la R&D et industrialisation des stations solaires, 35% pour le déploiement commercial dans le Saïss et 20% pour le fonds de roulement."),
            (4, "Page 4 - Équipe Fondatrice", "Équipe fondatrice : Amine El Fassi (CEO & Co-fondateur, profil MRE rentré de France après 7 ans en irrigation) et Youssef Bennani (CTO & Co-fondateur, ingénieur INPT spécialisé en IoT agricole).")
        ]
        for p_num, sec, content in passages_data:
            db.add(Passage(
                id=str(uuid.uuid4()),
                project_id=p_smartdrop_id,
                version_id=v_smartdrop_id,
                document_id=doc_smartdrop_id,
                page_number=p_num,
                section_title=sec,
                content=content
            ))

        # Reel SmartDrop
        reel_smartdrop = Reel(
            id="reel-smartdrop-001",
            project_id=p_smartdrop_id,
            owner_id=porteur.id,
            title="Pitch SmartDrop : L'irrigation solaire du futur au Saïss",
            video_path=str(smartdrop_mp4_path),
            file_size_bytes=os.path.getsize(smartdrop_mp4_path) if smartdrop_mp4_path.exists() else 500000,
            duration_seconds=30.0,
            width=720,
            height=1280,
            is_vertical=True,
            transcript="Bonjour, je suis Amine El Fassi, fondateur de SmartDrop. Dans la plaine de Fès-Saïss, nous économisons 40% d'eau grâce à nos capteurs solaires connectés. Rejoignez notre tour de table d'amorçage de 800 000 DH.",
            status="published"
        )
        db.add(reel_smartdrop)

        # Autorisation investisseur pré-accordée pour Karim Tazi
        db.add(InvestorAuthorization(
            id=str(uuid.uuid4()),
            investor_id=investisseur.id,
            project_id=p_smartdrop_id,
            status="granted",
            granted_by=admin.id,
            notes="Accès complet validé pour investisseur MRE vérifié."
        ))

        # ==========================================
        # 4. PROJET ARGANTRACE (SOUSS-MASSA)
        # ==========================================
        p_argania_id = "proj-argania-souss-002"
        v_argania_id = "ver-argania-v1-002"
        proj_argania = Project(
            id=p_argania_id,
            title="ArganTrace",
            slug="argantrace-souss-massa",
            sector="Traçabilité Bio & Export",
            region="Souss-Massa",
            city="Agadir • Souss-Massa",
            stage="MVP Validé",
            target_amount_dh=650000.0,
            image_url="/images/projects/argantrace.jpg",
            reliability_score="99/100",
            cri_label="16 Coopératives MRE",
            status="published",
            owner_id=porteur.id,
            current_version_id=v_argania_id
        )
        db.add(proj_argania)

        ver_argania = ProjectVersion(
            id=v_argania_id,
            project_id=p_argania_id,
            version_number=1,
            summary="Plateforme blockchain de certification d'origine et traçabilité moléculaire de l'huile d'argan bio pour sécuriser les exportations premium vers l'Europe et l'Amérique du Nord.",
            detailed_description="Fédérant 16 coopératives féminines dans la région d'Agadir-Taroudant, ArganTrace recherche 650 000 MAD pour ouvrir sa plateforme logistique d'export.",
            team_description="Khadija Idrissi (Présidente fondatrice) & Omar Benmoussa (Supply Chain).",
            target_amount_dh=650000.0,
            stage="MVP Validé",
            status="published"
        )
        db.add(ver_argania)

        reel_argania = Reel(
            id="reel-argania-002",
            project_id=p_argania_id,
            owner_id=porteur.id,
            title="Pitch ArganTrace : Valorisation & Traçabilité de l'or vert du Souss",
            video_path=str(argania_mp4_path),
            file_size_bytes=os.path.getsize(argania_mp4_path) if argania_mp4_path.exists() else 500000,
            duration_seconds=30.0,
            width=720,
            height=1280,
            is_vertical=True,
            transcript="Découvrez ArganTrace : nous combinons savoir-faire ancestral des coopératives d'Agadir et traçabilité moderne pour exporter l'huile d'argan bio au juste prix.",
            status="published"
        )
        db.add(reel_argania)

        # ==========================================
        # 5. AUTRES PROJETS POUR LES FILTRES
        # ==========================================
        proj_solar = Project(
            id="proj-solar-ouarzazate-004",
            title="Atlas Solar Pumping",
            slug="atlas-solar-pumping",
            sector="Énergies Vertes",
            region="Drâa-Tafilalet",
            city="Ouarzazate • Drâa-Tafilalet",
            stage="En Croissance",
            target_amount_dh=1500000.0,
            image_url="/images/projects/atlas_solar.jpg",
            reliability_score="96/100",
            cri_label="Audit CRI Conforme",
            status="published",
            owner_id=porteur.id
        )
        ver_solar = ProjectVersion(
            id="ver-solar-v1-004",
            project_id="proj-solar-ouarzazate-004",
            version_number=1,
            summary="Pompage solaire autonome couplé à des batteries au sodium-ion et maintenance prédictive par GSM pour les oasis et périmètres agricoles isolés de la région Drâa-Tafilalet.",
            detailed_description="Déploiement de micro-grids solaires à Ouarzazate pour l'électrification rurale productive et le pompage solaire.",
            target_amount_dh=1500000.0,
            stage="En Croissance",
            status="published"
        )
        proj_solar.current_version_id = ver_solar.id
        db.add_all([proj_solar, ver_solar])

        proj_coldchain = Project(
            id="proj-coldchain-casa-005",
            title="Casablanca ColdChain",
            slug="casablanca-coldchain",
            sector="Logistique Pharma & Santé",
            region="Casablanca-Settat",
            city="Casablanca • Casablanca-Settat",
            stage="En Croissance",
            target_amount_dh=2200000.0,
            image_url="/images/projects/coldchain.jpg",
            reliability_score="97/100",
            cri_label="Flotte Électrique",
            status="published",
            owner_id=porteur.id
        )
        ver_coldchain = ProjectVersion(
            id="ver-coldchain-v1-005",
            project_id="proj-coldchain-casa-005",
            version_number=1,
            summary="Réseau de micro-entrepôts frigorifiques urbains automatisés pour vaccins, insuline et biotechnologies, avec certification temps réel pour le Grand Casablanca et Berrechid.",
            detailed_description="Casablanca ColdChain garantit la chaîne du froid pharmaceutique avec 100% de flotte de camionnettes électriques.",
            target_amount_dh=2200000.0,
            stage="En Croissance",
            status="published"
        )
        proj_coldchain.current_version_id = ver_coldchain.id
        db.add_all([proj_coldchain, ver_coldchain])

        proj_atlaspay = Project(
            id="proj-atlaspay-casa-003",
            title="AtlasPay",
            slug="atlaspay-fintech-casa",
            sector="Fintech",
            region="Casablanca-Settat",
            city="Casablanca Finance City",
            stage="Croissance",
            target_amount_dh=2500000.0,
            image_url="/images/projects/atlaspay.jpg",
            reliability_score="95/100",
            cri_label="Agrément Bank Al-Maghrib",
            status="published",
            owner_id=porteur.id
        )
        ver_atlaspay = ProjectVersion(
            id="ver-atlaspay-v1-003",
            project_id="proj-atlaspay-casa-003",
            version_number=1,
            summary="Solution d'encaissement et de paiement transfrontalier simplifiée pour les commerçants et la diaspora MRE.",
            detailed_description="AtlasPay connecte les banques marocaines et les réseaux de transfert européens pour réduire les frais de transfert des MRE de 60%.",
            target_amount_dh=2500000.0,
            stage="Croissance",
            status="published"
        )
        proj_atlaspay.current_version_id = ver_atlaspay.id
        db.add_all([proj_atlaspay, ver_atlaspay])

        # Vidéos fournies pour le catalogue : ressources de pitch associées
        # aux trois premiers projets publiés, dans l'ordre affiché.
        imported_reels = [
            ("reel-import-atlaspay-001", "proj-atlaspay-casa-003", "Ressource pitch · 1 Minute to Pitch Her Startup!", "pitch_startup_1_minute.mp4", 54.5),
            ("reel-import-coldchain-002", "proj-coldchain-casa-005", "Ressource pitch · 11 Slides Pitch Deck Template — Start-Up", "pitch_deck_11_slides.mp4", 42.9),
            ("reel-import-solar-003", "proj-solar-ouarzazate-004", "Ressource pitch · Build Your Pitch Deck", "build_your_pitch_deck.mp4", 15.0),
        ]
        for reel_id, project_id, title, filename, duration in imported_reels:
            video_path = settings.STORAGE_PATH / "reels" / filename
            if video_path.is_file():
                db.add(Reel(
                    id=reel_id,
                    project_id=project_id,
                    owner_id=porteur.id,
                    title=title,
                    video_path=str(video_path),
                    file_size_bytes=video_path.stat().st_size,
                    duration_seconds=duration,
                    width=480,
                    height=854,
                    is_vertical=True,
                    status="published"
                ))

        # ==========================================
        # 6. DEMANDE DE MISE EN RELATION DÉMO
        # ==========================================
        contact_req = ContactRequest(
            id="req-contact-demo-001",
            project_id=p_smartdrop_id,
            investor_id=investisseur.id,
            message="Bonjour Amine, très impressionné par vos résultats d'économie d'eau de 40% dans le Saïss. Échangeons sur votre levée d'amorçage de 800 000 DH.",
            status="pending"
        )
        db.add(contact_req)

        db.commit()

    finally:
        db.close()

if __name__ == "__main__":
    seed_database(force_reset=True)
    print("Base de données InvestMap initialisée avec succès avec SmartDrop et profils de test.")
