from .models import Notification, Profile
from django.db.utils import OperationalError, ProgrammingError


def notifications_processor(request):
    if request.user.is_authenticated:
        try:
            unread_count = Notification.objects.filter(user=request.user, est_lue=False).count()
            is_certified = bool(
                request.user.is_superuser
                or Profile.objects.filter(user=request.user, est_certifie=True).exists()
            )
            return {
                'unread_notifications_count': unread_count,
                'user_is_certified': is_certified,
            }
        except (OperationalError, ProgrammingError):
            # Évite de planter tout le site si les migrations ne sont pas encore passées sur le serveur
            return {'unread_notifications_count': 0, 'user_is_certified': False}
    return {'unread_notifications_count': 0, 'user_is_certified': False}
