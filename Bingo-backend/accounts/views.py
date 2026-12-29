from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .authentication import GuestUser
from .serializers import LoginSerializer, RegisterSerializer, UserSerializer


class CurrentPlayerView(APIView):
    """Returns the current authenticated player's info."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if isinstance(user, GuestUser):
            player = user.player
            if player:
                return Response({
                    'player_id': str(player.id),
                    'display_name': player.display_name,
                    'is_host': player.is_host,
                    'is_guest': True,
                })
        return Response({'detail': 'No player found.'}, status=404)


class RegisterView(APIView):
    """Register a new user account."""
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            # Format errors nicely for frontend
            errors = serializer.errors
            first_err = next(iter(errors.values()))[0]
            return Response({'message': first_err}, status=status.HTTP_400_BAD_REQUEST)

        username = serializer.validated_data['username']
        email = serializer.validated_data['email']
        password = serializer.validated_data['password']

        try:
            with transaction.atomic():
                user = User.objects.create_user(username=username, email=email, password=password)
        except IntegrityError:
            return Response({'message': 'Username unavailable.'}, status=status.HTTP_400_BAD_REQUEST)
        refresh = RefreshToken.for_user(user)

        return Response({
            'user': UserSerializer(user).data,
            'token': str(refresh.access_token),
        }, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """Authenticate and log in a user."""
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            errors = serializer.errors
            first_err = next(iter(errors.values()))[0]
            return Response({'message': first_err}, status=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data['email']
        password = serializer.validated_data['password']

        try:
            user_obj = User.objects.get(email__iexact=email)
        except (User.DoesNotExist, User.MultipleObjectsReturned):
            return Response({'message': 'Invalid email or password.'}, status=status.HTTP_400_BAD_REQUEST)

        user = authenticate(username=user_obj.username, password=password)
        if not user:
            return Response({'message': 'Invalid email or password.'}, status=status.HTTP_400_BAD_REQUEST)

        refresh = RefreshToken.for_user(user)

        return Response({
            'user': UserSerializer(user).data,
            'token': str(refresh.access_token),
        }, status=status.HTTP_200_OK)
