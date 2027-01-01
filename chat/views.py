from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Max, Q, OuterRef, Subquery
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from core.models import Advertisement
from .models import Conversation, Message
from .events import notify_users
from django.http import JsonResponse


def conversations(user):
    return Conversation.objects.select_related('ad__owner', 'buyer').filter(
        Q(buyer=user) | Q(ad__owner=user)
    )


@login_required
@never_cache
def inbox(request):
    last_message = Message.objects.filter(conversation=OuterRef('pk')).order_by('-pk')
    rooms = conversations(request.user).annotate(
        last_body=Subquery(last_message.values('body')[:1]),
        last_time=Subquery(last_message.values('created_at')[:1]),
        last_sender=Subquery(last_message.values('sender_id')[:1]),
        latest=Max('messages__id'),
        new_count=Count('messages', filter=Q(messages__unread=True) & ~Q(messages__sender=request.user)),
    ).order_by('-latest')
    query = request.GET.get('q', '').strip()[:160]
    unread_only = request.GET.get('unread') == '1'
    if query:
        rooms = rooms.filter(Q(ad__title__icontains=query) | Q(buyer__first_name__icontains=query) | Q(buyer__last_name__icontains=query) | Q(ad__owner__first_name__icontains=query) | Q(ad__owner__last_name__icontains=query))
    if unread_only:
        rooms = rooms.filter(new_count__gt=0)
    return render(request, 'chat/inbox.html', {'rooms': rooms, 'query': query, 'unread_only': unread_only})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def room(request, pk=None, ad_id=None):
    if ad_id is not None:
        ad = get_object_or_404(Advertisement, pk=ad_id, status=Advertisement.Status.APPROVED,
                               contact_chat=True, owner__isnull=False)
        if ad.owner_id == request.user.pk:
            return redirect('chat:inbox')
        conversation = Conversation.objects.filter(ad=ad, buyer=request.user).first()
        if conversation and request.method == 'GET':
            return redirect('chat:room', pk=conversation.pk)
    else:
        conversation = get_object_or_404(conversations(request.user), pk=pk)
        ad = conversation.ad

    error = ''
    if request.method == 'POST':
        body = request.POST.get('body', '').strip()
        if not ad.contact_chat or ad.status != Advertisement.Status.APPROVED or not ad.owner_id:
            error = 'ارسال پیام برای این آگهی غیرفعال است.'
        elif not body or len(body) > 2000:
            error = 'متن پیام باید بین ۱ تا ۲۰۰۰ نویسه باشد.'
        else:
            with transaction.atomic():
                if conversation is None:
                    conversation, _ = Conversation.objects.get_or_create(ad=ad, buyer=request.user)
                Message.objects.create(conversation=conversation, sender=request.user, body=body)
            async_to_sync(get_channel_layer().group_send)(
                f'room.{conversation.pk}', {'type': 'room.changed'})
            notify_users(conversation)
            return redirect('chat:room', pk=conversation.pk)

    history = list(conversation.messages.order_by('pk')) if conversation else []
    if history:
        changed = conversation.messages.filter(pk__lte=history[-1].pk, unread=True).exclude(sender=request.user).update(unread=False)
        if changed:
            notify_users(conversation)
            async_to_sync(get_channel_layer().group_send)(
                f'room.{conversation.pk}', {'type': 'room.changed'})
    context = {'ad': ad, 'room': conversation, 'history': history, 'error': error,
               'peer': conversation.buyer if conversation and ad.owner_id == request.user.pk else ad.owner}
    if request.headers.get('X-Chat-History') == '1':
        return render(request, 'chat/history.html', context)
    return render(request, 'chat/room.html', context)


@login_required
@never_cache
def unread_count(request):
    count = Message.objects.filter(conversation__in=conversations(request.user), unread=True).exclude(sender=request.user).count()
    return JsonResponse({'count': count})
