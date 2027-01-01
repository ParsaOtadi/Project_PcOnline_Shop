from uuid import UUID, uuid4
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Max, Q, OuterRef, Subquery
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from core.models import Advertisement
from .models import Conversation, Message
from .events import notify_room, notify_users
from django.http import JsonResponse


HISTORY_PAGE_SIZE = 50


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

    after = before = None
    try:
        for name in ('after', 'before'):
            raw = request.GET.get(name)
            if raw is not None:
                if not raw.isascii() or not raw.isdecimal() or len(raw) > 19:
                    raise ValueError
                value = int(raw)
                if value > 9223372036854775807 or (name == 'before' and value == 0):
                    raise ValueError
                if name == 'after':
                    after = value
                else:
                    before = value
        if after is not None and before is not None:
            raise ValueError
    except ValueError:
        return JsonResponse({'error': 'نشانگر تاریخچه نامعتبر است.'}, status=400)

    error = ''
    idempotency_key = uuid4()
    if request.method == 'POST':
        body = request.POST.get('body', '').strip()
        raw_key = request.headers.get('Idempotency-Key') or request.POST.get('idempotency_key')
        # Keep older clients working; the browser form always supplies a key.
        key = None
        if raw_key:
            try:
                key = UUID(raw_key)
            except (ValueError, AttributeError):
                return JsonResponse({'error': 'کلید درخواست نامعتبر است.'}, status=400)
            idempotency_key = key
        if not ad.contact_chat or ad.status != Advertisement.Status.APPROVED or not ad.owner_id:
            error = 'ارسال پیام برای این آگهی غیرفعال است.'
        elif not body or len(body) > 2000:
            error = 'متن پیام باید بین ۱ تا ۲۰۰۰ نویسه باشد.'
        else:
            with transaction.atomic():
                if conversation is None:
                    conversation, _ = Conversation.objects.get_or_create(ad=ad, buyer=request.user)
                if key is None:
                    message = Message.objects.create(conversation=conversation, sender=request.user, body=body)
                    created = True
                else:
                    message, created = Message.objects.get_or_create(
                        sender=request.user, idempotency_key=key,
                        defaults={'conversation': conversation, 'body': body},
                    )
                    if message.conversation_id != conversation.pk or message.body != body:
                        transaction.set_rollback(True)
                        return JsonResponse({'error': 'این کلید قبلاً برای پیام دیگری استفاده شده است.'}, status=409)
                if created:
                    notify_room(conversation)
                    notify_users(conversation)
            if request.headers.get('X-Chat-Send') == '1':
                return JsonResponse({
                    'url': reverse('chat:room', kwargs={'pk': conversation.pk}),
                    'message_id': str(message.pk), 'idempotency_key': str(uuid4()),
                    'room_id': str(conversation.pk),
                })
            return redirect('chat:room', pk=conversation.pk)

    if error and request.headers.get('X-Chat-Send') == '1':
        return JsonResponse({'error': error}, status=400)

    history = []
    has_more = False
    read_through = None
    if conversation:
        messages = conversation.messages.all()
        if after is not None:
            page = list(messages.filter(pk__gt=after).order_by('pk')[:HISTORY_PAGE_SIZE + 1])
            history = page[:HISTORY_PAGE_SIZE]
        else:
            if before is not None:
                messages = messages.filter(pk__lt=before)
            page = list(messages.order_by('-pk')[:HISTORY_PAGE_SIZE + 1])
            history = list(reversed(page[:HISTORY_PAGE_SIZE]))
        has_more = len(page) > HISTORY_PAGE_SIZE
        # Opening the room acknowledges incoming messages through the displayed cursor.
        # Never mark messages that arrive beyond this page as read.
        read_limit = history[-1].pk if history else after
        if read_limit:
            peer_id = conversation.buyer_id if ad.owner_id == request.user.pk else ad.owner_id
            changed = conversation.messages.filter(
                pk__lte=read_limit, unread=True, sender_id=peer_id,
            ).update(unread=False)
            if changed:
                notify_users(conversation)
                notify_room(conversation)
        read_through = conversation.messages.filter(sender=request.user, unread=False).aggregate(
            latest=Max('pk'),
        )['latest']
    context = {
        'ad': ad, 'room': conversation, 'history': history, 'error': error,
        'idempotency_key': idempotency_key,
        'has_older': has_more if after is None else False,
        'first_id': str(history[0].pk) if history else '0',
        'last_id': str(history[-1].pk) if history else '0',
        'peer': conversation.buyer if conversation and ad.owner_id == request.user.pk else ad.owner,
    }
    if request.headers.get('X-Chat-History') == '1':
        return JsonResponse({
            'html': render_to_string('chat/history.html', context, request=request) if history else '',
            'first_id': str(history[0].pk) if history else None,
            'last_id': str(history[-1].pk) if history else None,
            'has_more': has_more,
            'read_through': str(read_through) if read_through is not None else None,
        })
    return render(request, 'chat/room.html', context)


@login_required
@never_cache
def unread_count(request):
    count = Message.objects.filter(conversation__in=conversations(request.user), unread=True).exclude(sender=request.user).count()
    return JsonResponse({'count': count})
