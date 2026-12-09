import os
from django.core.cache import cache
from .models import Notification, Profile
from django.db.utils import OperationalError, ProgrammingError


def notifications_processor(request):
    g_verif = (os.environ.get('GOOGLE_SITE_VERIFICATION') or '').strip()
    if request.path.startswith(('/static/', '/media/', '/thumb-pdf/', '/proxy-')):
        return {'unread_notifications_count': 0, 'user_is_certified': False, 'google_site_verification': g_verif}
    user = getattr(request, 'user', None)
    if user and user.is_authenticated:
        ck = f'sdm_ctx_user_v1_{user.id}'
        cached = cache.get(ck)
        if cached is not None:
            cached['google_site_verification'] = g_verif
            return cached
        try:
            unread_count = Notification.objects.filter(user=user, est_lue=False).count()
            is_certified = bool(
                user.is_superuser
                or Profile.objects.filter(user=user, est_certifie=True).exists()
            )
            data = {
                'unread_notifications_count': unread_count,
                'user_is_certified': is_certified,
                'google_site_verification': g_verif,
            }
            cache.set(ck, data, 30)
            return data
        except (OperationalError, ProgrammingError):
            return {'unread_notifications_count': 0, 'user_is_certified': False, 'google_site_verification': g_verif}
    return {'unread_notifications_count': 0, 'user_is_certified': False, 'google_site_verification': g_verif}
