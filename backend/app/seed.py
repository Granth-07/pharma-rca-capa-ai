import asyncio
import uuid
import hashlib
from datetime import datetime, timezone
from sqlalchemy import select
from backend.app.core.database import AsyncSessionLocal, async_engine, Base
from backend.app.models import (
    Case, CaseIntake, CaseSource, Passage, EvidenceAssessment,
    Hypothesis, HypothesisEvidenceLink, CapaAction, AuditEvent
)
from backend.app.core.config import settings


async def seed_database():
    print("Initializing database tables for seed...")
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        # Check if seed case already exists
        res = await db.execute(select(Case).where(Case.reference == "DEV-2026-001"))
        existing = res.scalar_one_or_none()
        if existing:
            print("Seed case DEV-2026-001 already exists. Skipping seed.")
            return

        print("Seeding synthetic API manufacturing deviation case DEV-2026-001...")

        case_id = str(uuid.uuid4())
        case = Case(
            id=case_id,
            reference="DEV-2026-001",
            title="Exothermic Temperature Excursion in Reactor R-102 during Coupling",
            severity="CRITICAL",
            status="IN_INVESTIGATION",
            current_revision=1,
            created_at=datetime.now(timezone.utc)
        )
        db.add(case)

        # Intake
        intake_id = str(uuid.uuid4())
        intake = CaseIntake(
            id=intake_id,
            case_id=case_id,
            deviation_ref="DEV-2026-001",
            title="Exothermic Temperature Excursion in Reactor R-102 during Coupling",
            event_timestamp="2026-11-04 14:15:00 UTC",
            reporting_area="API Synthesis Bay 2",
            product_name="Atorvastatin Calcium Trihydrate Intermediate",
            batch_numbers=["BAT-2026-X88"],
            manufacturing_step="Step 4 - Catalytic Coupling & Sulfonation",
            equipment_id="Reactor R-102 / Coolant Valve CV-102",
            expected_condition="Cooling jacket coolant inlet temperature maintained between 18.0°C and 22.0°C; reaction temperature stable at 35.0°C ± 2.0°C.",
            observed_condition="At 14:15 UTC, sensor TT-102 indicated temperature ramp to 42.5°C over 8 minutes. Coolant supply valve CV-102 remained stuck at 20% open despite DCS 100% demand.",
            problem_statement="Uncontrolled exothermic temperature excursion exceeding 38.0°C critical process parameter threshold during active coupling stage for batch BAT-2026-X88.",
            impact_scope="Direct product quality impact on batch BAT-2026-X88 (potential sulfonation impurity isomer profile shift). Precursor lot INT-441 verified intact.",
            immediate_containment="Reagent addition halted immediately; coolant valve CV-102 manually opened via bypass line. Reaction mixture stabilized at 25°C under nitrogen purge.",
            missing_information=["Secondary sensor TT-102B calibration certificate", "DCS loop controller signal telemetry"],
            conflicting_values=[],
            field_citations={},
            reviewer_overrides={},
            confirmed_at=datetime.now(timezone.utc),
            confirmed_by=settings.AUDIT_ACTOR
        )
        db.add(intake)

        # Source 1: Shift Supervisor Log
        source1_content = (
            "SHIFT LOG ENTRY - API SYNTHESIS BAY 2\n"
            "Date: 2026-11-04 | Shift: Day (07:00 - 19:00 UTC) | Supervisor: J. Doe (Lead Operator)\n"
            "Line: Synthesis Reactor R-102 | Batch: BAT-2026-X88 | Product: Atorvastatin Interm.\n"
            "At 14:15 UTC during active addition of coupling reagent B, TT-102 indicated reactor temperature jumped from 34.8C to 42.5C.\n"
            "Coolant valve CV-102 was found sluggish and unresponsive on DCS screen (demanded 100%, physical position 20%).\n"
            "Immediate containment: Manual bypass valve was opened at 14:22 UTC to arrest exotherm. Reaction quenched to 25C."
        )
        source1_id = str(uuid.uuid4())
        source1 = CaseSource(
            id=source1_id,
            case_id=case_id,
            source_type="TEXT_NOTE",
            filename="Shift_Supervisor_Log_2026-11-04.txt",
            file_hash=hashlib.sha256(source1_content.encode("utf-8")).hexdigest(),
            raw_content=source1_content,
            parsed_metadata={"lines": 7, "author": "J. Doe", "timestamp": "2026-11-04 14:30:00"}
        )
        db.add(source1)

        p1_id = str(uuid.uuid4())
        passage1 = Passage(
            id=p1_id,
            case_source_id=source1_id,
            case_id=case_id,
            passage_index=1,
            start_line=4,
            end_line=5,
            text_content="At 14:15 UTC during active addition of coupling reagent B, TT-102 indicated reactor temperature jumped from 34.8C to 42.5C. Coolant valve CV-102 was found sluggish and unresponsive on DCS screen (demanded 100%, physical position 20%).",
            locator_hash=hashlib.md5("p1_shift_log".encode()).hexdigest()
        )
        db.add(passage1)

        # Source 2: Maintenance Work Order
        source2_content = (
            "CMMS WORK ORDER REPORT - WO-9941\n"
            "Equipment: R-102 Coolant Valve CV-102 | Work Type: Emergency Corrective Inspection\n"
            "Technician: M. Ramos (Piping & Instrumentation Specialist)\n"
            "Findings: Inspection revealed torn elastomeric diaphragm in pneumatic actuator chamber. Air pressure bled down to 0.8 bar, preventing valve spring compression beyond 20% travel.\n"
            "Action Taken: Replaced actuator diaphragm assembly kit (Part #ACT-552). Performed 5-point calibration stroke test. Valve modulated freely 0-100%."
        )
        source2_id = str(uuid.uuid4())
        source2 = CaseSource(
            id=source2_id,
            case_id=case_id,
            source_type="TEXT_NOTE",
            filename="Maintenance_Work_Order_WO-9941.txt",
            file_hash=hashlib.sha256(source2_content.encode("utf-8")).hexdigest(),
            raw_content=source2_content,
            parsed_metadata={"work_order": "WO-9941", "technician": "M. Ramos"}
        )
        db.add(source2)

        p2_id = str(uuid.uuid4())
        passage2 = Passage(
            id=p2_id,
            case_source_id=source2_id,
            case_id=case_id,
            passage_index=2,
            start_line=4,
            end_line=4,
            text_content="Findings: Inspection revealed torn elastomeric diaphragm in pneumatic actuator chamber. Air pressure bled down to 0.8 bar, preventing valve spring compression beyond 20% travel.",
            locator_hash=hashlib.md5("p2_maintenance".encode()).hexdigest()
        )
        db.add(passage2)

        # Evidence assessments
        ev1 = EvidenceAssessment(
            id=str(uuid.uuid4()),
            case_id=case_id,
            passage_id=p1_id,
            relevance="DIRECT",
            reliability_rationale="Contemporary electronic shift log signed by qualified shift supervisor.",
            qualification_status="QUALIFIED",
            updated_by=settings.AUDIT_ACTOR
        )
        ev2 = EvidenceAssessment(
            id=str(uuid.uuid4()),
            case_id=case_id,
            passage_id=p2_id,
            relevance="DIRECT",
            reliability_rationale="CMMS instrument maintenance work order with physical diagnostic teardown observations.",
            qualification_status="QUALIFIED",
            updated_by=settings.AUDIT_ACTOR
        )
        db.add_all([ev1, ev2])

        # 5 Whys Hypotheses
        w1_id = str(uuid.uuid4())
        w1 = Hypothesis(
            id=w1_id,
            case_id=case_id,
            method="FIVE_WHYS",
            category="STEP_1",
            statement="Why did the reaction mixture temperature rise to 42.5°C? Cooling jacket flow was insufficient to remove catalytic coupling exotherm.",
            status="SUPPORTED",
            order_index=1
        )
        w2_id = str(uuid.uuid4())
        w2 = Hypothesis(
            id=w2_id,
            case_id=case_id,
            method="FIVE_WHYS",
            category="STEP_2",
            statement="Why was cooling jacket flow insufficient? Coolant valve CV-102 was physically throttled at 20% open despite 100% cooling command.",
            status="SUPPORTED",
            order_index=2
        )
        w3_id = str(uuid.uuid4())
        w3 = Hypothesis(
            id=w3_id,
            case_id=case_id,
            method="FIVE_WHYS",
            category="STEP_3",
            statement="Why did valve CV-102 fail to modulate open? The pneumatic actuator diaphragm suffered an elastomeric rupture causing instrument air pressure loss.",
            status="CONFIRMED",
            is_primary_cause=True,
            rationale="Physical teardown confirmed actuator diaphragm tear in WO-9941.",
            order_index=3
        )
        db.add_all([w1, w2, w3])

        # Link evidence to w3
        link = HypothesisEvidenceLink(
            id=str(uuid.uuid4()),
            hypothesis_id=w3_id,
            passage_id=p2_id,
            link_type="SUPPORTS",
            notes="WO-9941 confirms actuator diaphragm rupture"
        )
        db.add(link)

        # Fishbone Hypotheses
        f_machines = Hypothesis(
            id=str(uuid.uuid4()),
            case_id=case_id,
            method="FISHBONE",
            category="MACHINES",
            statement="Pneumatic actuator diaphragm tear on cooling valve CV-102",
            status="CONFIRMED",
            is_primary_cause=True,
            order_index=1
        )
        f_measurement = Hypothesis(
            id=str(uuid.uuid4()),
            case_id=case_id,
            method="FISHBONE",
            category="MEASUREMENT",
            statement="Thermocouple TT-102 calibration drift or false alarm",
            status="RULED_OUT",
            rationale="Manual thermometer confirmed independent temperature of 41.8°C.",
            order_index=2
        )
        f_people = Hypothesis(
            id=str(uuid.uuid4()),
            case_id=case_id,
            method="FISHBONE",
            category="PEOPLE",
            statement="Operator delayed reagent feed rate or charged incorrect excess",
            status="RULED_OUT",
            rationale="Automated mass flowmeter records confirmed exact recipe charging profile.",
            order_index=3
        )
        db.add_all([f_machines, f_measurement, f_people])

        # CAPA Actions
        capa1 = CapaAction(
            id=str(uuid.uuid4()),
            case_id=case_id,
            hypothesis_id=w3_id,
            action_type="CORRECTIVE",
            title="Replace actuator diaphragm and recalibrate CV-102",
            description="Replace degraded elastomeric diaphragm on CV-102 with reinforced fluoropolymer diaphragm. Conduct 5-point stroke calibration check.",
            rationale="Eliminates immediate physical cause of valve failure on R-102.",
            owner_role="Instrumentation Lead",
            owner_name="M. Ramos",
            due_date="2026-11-15",
            priority="HIGH",
            verification_metric="Full travel response (0-100%) within 3.5 seconds across 10 test cycles",
            verification_target="100% stroke compliance without air pressure leakage",
            effectiveness_window_days=30,
            status="APPROVED",
            effectiveness_outcome="PENDING"
        )
        capa2 = CapaAction(
            id=str(uuid.uuid4()),
            case_id=case_id,
            hypothesis_id=w3_id,
            action_type="PREVENTIVE",
            title="Implement annual preventive overhaul & DCS position discrepancy alarm across R-101 to R-106",
            description="1. Add DCS interlock alarm detecting >10% discrepancy between commanded valve position and physical feedback for >15 seconds. 2. Institute 12-month preventive actuator maintenance across all API reactor trains.",
            rationale="Prevents repeat undetected valve failure and catches sluggish modulation before temperature excursion occurs.",
            owner_role="Plant Automation & Engineering Lead",
            owner_name="S. Patel",
            due_date="2026-12-05",
            priority="HIGH",
            verification_metric="DCS discrepancy alarm test verification & zero undetected valve failures across 10 commercial batches",
            verification_target="Zero uncommanded exotherms across next 10 consecutive commercial batches",
            effectiveness_window_days=60,
            status="APPROVED",
            effectiveness_outcome="PENDING"
        )
        db.add_all([capa1, capa2])

        # Audit events
        audit1 = AuditEvent(
            id=str(uuid.uuid4()),
            case_id=case_id,
            event_type="CASE_INITIALIZED",
            actor=settings.AUDIT_ACTOR,
            delta={"reference": "DEV-2026-001", "status": "IN_INVESTIGATION"},
            note="Seeded synthetic API deviation case"
        )
        db.add(audit1)

        await db.commit()
        print("Seed completed successfully: DEV-2026-001 created with intake, evidence, RCA, and CAPAs.")


if __name__ == "__main__":
    asyncio.run(seed_database())
