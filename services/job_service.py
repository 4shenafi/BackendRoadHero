"""
Job lifecycle service — centralises all business logic for service requests.

Views call these methods instead of embedding logic directly.
All state-changing methods are wrapped in transaction.atomic().
"""

import logging
from dataclasses import dataclass
from typing import Optional

from django.db import transaction
from django.utils import timezone

from apps.core.models import AuditLog
from apps.notifications.models import Notification
from apps.services.models import JobBroadcastOffer, ServiceRequest

logger = logging.getLogger(__name__)


@dataclass
class JobResult:
    """Lightweight return object for service methods."""
    success: bool
    job: Optional[ServiceRequest] = None
    error: str = ""
    error_code: str = ""


class JobService:
    """Stateless service class — all methods are @staticmethod."""

    # ── Broadcast ────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def create_broadcast(
        driver,
        category_id: int,
        description: str = "",
        incident_location=None,
        incident_address: str = "",
        vehicle_id: int = None,
        is_emergency: bool = True,
        is_scheduled: bool = False,
        scheduled_time=None,
        photo_urls: list = None,
        broadcast_radius_km: float = 10.0,
    ) -> JobResult:
        """Create a new service request and broadcast to nearby providers."""
        from apps.services.models import ServiceCategory

        # Validate no active request
        active = ServiceRequest.objects.filter(
            driver=driver,
            status__in=ServiceRequest.ACTIVE_STATUSES,
        ).exists()
        if active:
            return JobResult(
                success=False,
                error="You already have an active service request.",
                error_code="ACTIVE_REQUEST_EXISTS",
            )

        try:
            category = ServiceCategory.objects.get(pk=category_id, is_active=True)
        except ServiceCategory.DoesNotExist:
            return JobResult(
                success=False,
                error="Invalid service category.",
                error_code="INVALID_CATEGORY",
            )

        from datetime import timedelta
        broadcast_ttl = timedelta(minutes=30) if is_emergency else timedelta(hours=24)

        sr = ServiceRequest.objects.create(
            driver=driver,
            category=category,
            description=description,
            incident_location=incident_location,
            incident_address=incident_address,
            vehicle_id=vehicle_id,
            is_scheduled=is_scheduled,
            scheduled_time=scheduled_time,
            is_emergency=is_emergency,
            photo_urls=photo_urls or [],
            broadcast_radius_km=broadcast_radius_km,
            broadcast_expires_at=timezone.now() + broadcast_ttl,
            request_stage=ServiceRequest.RequestStage.BROADCAST,
        )

        logger.info(f"Job #{sr.pk} broadcast created by driver {driver.pk}")

        # Fire async broadcast task
        from tasks.job_tasks import broadcast_to_providers
        broadcast_to_providers.delay(sr.pk, broadcast_radius_km)

        return JobResult(success=True, job=sr)

    # ── Accept ───────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def accept_job(
        job_id: int,
        provider,
        technician_id: int = None,
        eta_minutes: int = None,
    ) -> JobResult:
        """Provider accepts a broadcast job."""
        try:
            sr = ServiceRequest.objects.select_for_update().get(
                pk=job_id,
                status=ServiceRequest.Status.PENDING,
            )
        except ServiceRequest.DoesNotExist:
            return JobResult(
                success=False,
                error="Job not found or already taken.",
                error_code="NOT_FOUND",
            )

        sr.provider = provider
        sr.eta_minutes = eta_minutes

        if technician_id:
            from apps.provider.models import Technician
            try:
                tech = Technician.objects.get(
                    pk=technician_id, provider=provider, is_active=True,
                )
                sr.technician = tech
                tech.current_status = Technician.CurrentStatus.EN_ROUTE
                tech.current_job = sr
                tech.save(update_fields=["current_status", "current_job"])
            except Technician.DoesNotExist:
                pass

        sr.transition_to(ServiceRequest.Status.ACCEPTED)

        # Mark offer as accepted, expire others
        JobBroadcastOffer.objects.filter(
            job=sr, provider=provider,
        ).update(
            response=JobBroadcastOffer.Response.ACCEPTED,
            responded_at=timezone.now(),
        )
        JobBroadcastOffer.objects.filter(
            job=sr,
        ).exclude(
            provider=provider,
        ).update(
            response=JobBroadcastOffer.Response.EXPIRED,
            responded_at=timezone.now(),
        )

        # Notify driver
        from apps.core.push_utils import create_and_push
        provider_name = (
            getattr(provider, "provider_profile", None)
            and provider.provider_profile.business_name
        ) or provider.full_name
        create_and_push(
            user=sr.driver,
            title="Provider Found!",
            body=f"{provider_name} is on the way. ETA: {eta_minutes or '~'} minutes.",
            notif_type=Notification.Type.REQUEST,
            related_id=sr.pk,
            related_type="service_request",
        )

        logger.info(f"Job #{sr.pk} accepted by provider {provider.pk}")

        AuditLog.objects.create(
            actor=provider,
            action="job.accepted",
            resource_type="ServiceRequest",
            resource_id=sr.pk,
            new_value={"provider_id": provider.pk, "eta_minutes": eta_minutes},
        )

        return JobResult(success=True, job=sr)

    # ── Reject ───────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def reject_job(job_id: int, provider, reason: str = "") -> JobResult:
        """Provider rejects a broadcast job."""
        try:
            sr = ServiceRequest.objects.select_for_update().get(
                pk=job_id,
                provider=provider,
            )
        except ServiceRequest.DoesNotExist:
            return JobResult(
                success=False,
                error="Job not found.",
                error_code="NOT_FOUND",
            )

        if sr.status != ServiceRequest.Status.PENDING:
            return JobResult(
                success=False,
                error="Can only reject pending requests.",
                error_code="BAD_REQUEST",
            )

        sr.cancellation_reason = reason
        sr.transition_to(ServiceRequest.Status.REJECTED)

        # Notify driver
        from apps.core.push_utils import create_and_push
        create_and_push(
            user=sr.driver,
            title="Request Declined",
            body=f"Your service request was declined. Reason: {reason or 'Not specified'}.",
            notif_type=Notification.Type.REQUEST,
            related_id=sr.pk,
            related_type="service_request",
        )

        logger.info(f"Job #{sr.pk} rejected by provider {provider.pk}")
        return JobResult(success=True, job=sr)

    # ── Status Update ────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def update_status(
        job_id: int,
        provider,
        new_status: str,
        technician_id: int = None,
        internal_notes: str = "",
    ) -> JobResult:
        """Provider/technician updates job status."""
        try:
            sr = ServiceRequest.objects.select_for_update().get(
                pk=job_id, provider=provider,
            )
        except ServiceRequest.DoesNotExist:
            return JobResult(
                success=False,
                error="Job not found.",
                error_code="NOT_FOUND",
            )

        old_status = sr.status

        if technician_id and not sr.technician_id:
            from apps.provider.models import Technician
            try:
                tech = Technician.objects.get(
                    pk=technician_id, provider=provider, is_active=True,
                )
                sr.technician = tech
            except Technician.DoesNotExist:
                pass

        if internal_notes:
            sr.internal_notes = internal_notes

        sr.transition_to(new_status)

        # Update technician status
        if sr.technician:
            from apps.provider.models import Technician
            tech = sr.technician
            status_map = {
                ServiceRequest.Status.EN_ROUTE: Technician.CurrentStatus.EN_ROUTE,
                ServiceRequest.Status.ARRIVED: Technician.CurrentStatus.ON_JOB,
                ServiceRequest.Status.DIAGNOSING: Technician.CurrentStatus.ON_JOB,
                ServiceRequest.Status.IN_PROGRESS: Technician.CurrentStatus.ON_JOB,
                ServiceRequest.Status.COMPLETED: Technician.CurrentStatus.AVAILABLE,
            }
            new_tech_status = status_map.get(new_status)
            if new_tech_status:
                tech.current_status = new_tech_status
                if new_status == ServiceRequest.Status.COMPLETED:
                    tech.current_job = None
                    tech.jobs_completed += 1
                tech.save(update_fields=["current_status", "current_job", "jobs_completed"])

        logger.info(f"Job #{sr.pk} status: {old_status} → {new_status}")
        return JobResult(success=True, job=sr)

    # ── Confirm Completion (Driver) ──────────────────────────

    @staticmethod
    @transaction.atomic
    def confirm_completion(job_id: int, driver) -> JobResult:
        """Driver confirms job completion — triggers escrow release."""
        try:
            sr = ServiceRequest.objects.select_for_update().get(
                pk=job_id,
                driver=driver,
                status=ServiceRequest.Status.COMPLETED,
            )
        except ServiceRequest.DoesNotExist:
            return JobResult(
                success=False,
                error="Completed job not found.",
                error_code="NOT_FOUND",
            )

        if sr.completion_confirmed_at:
            return JobResult(
                success=False,
                error="Completion already confirmed.",
                error_code="ALREADY_CONFIRMED",
            )

        sr.completion_confirmed_at = timezone.now()
        sr.save(update_fields=["completion_confirmed_at", "updated_at"])

        # Release escrow if payment exists
        if hasattr(sr, "payment"):
            from services.payment_service import PaymentService
            PaymentService.release_escrow(sr.payment)

        logger.info(f"Job #{sr.pk} completion confirmed by driver {driver.pk}")
        return JobResult(success=True, job=sr)

    # ── Cancel ───────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def cancel_job(job_id: int, user, reason: str = "") -> JobResult:
        """Cancel a job (driver or provider)."""
        try:
            sr = ServiceRequest.objects.select_for_update().get(pk=job_id)
        except ServiceRequest.DoesNotExist:
            return JobResult(
                success=False,
                error="Job not found.",
                error_code="NOT_FOUND",
            )

        if sr.driver != user and sr.provider != user:
            return JobResult(
                success=False,
                error="Not authorized to cancel this job.",
                error_code="FORBIDDEN",
            )

        sr.cancellation_reason = reason
        sr.cancelled_by = user
        sr.transition_to(ServiceRequest.Status.CANCELLED)

        # Release inventory reservations
        from services.inventory_service import InventoryService
        InventoryService.release_reservations_for_job(sr)

        # Notify the other party
        from apps.core.push_utils import create_and_push
        other = sr.provider if user == sr.driver else sr.driver
        if other:
            create_and_push(
                user=other,
                title="Job Cancelled",
                body=f"The service request has been cancelled. Reason: {reason or 'Not specified'}.",
                notif_type=Notification.Type.REQUEST,
                related_id=sr.pk,
                related_type="service_request",
            )

        logger.info(f"Job #{sr.pk} cancelled by user {user.pk}")
        return JobResult(success=True, job=sr)
