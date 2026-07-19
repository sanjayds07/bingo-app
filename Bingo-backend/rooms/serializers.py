from rest_framework import serializers
from .models import GameRoom, Player


class PlayerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Player
        fields = ['id', 'display_name', 'is_host', 'is_connected', 'turn_order', 'joined_at']
        read_only_fields = fields


class PlayerPublicSerializer(serializers.ModelSerializer):
    """Public player info — safe to send to other players."""
    class Meta:
        model = Player
        fields = ['id', 'display_name', 'is_host', 'is_connected']
        read_only_fields = fields


class GameRoomSerializer(serializers.ModelSerializer):
    players = PlayerSerializer(many=True, read_only=True)
    player_count = serializers.IntegerField(read_only=True)
    host_name = serializers.SerializerMethodField()

    class Meta:
        model = GameRoom
        fields = [
            'id', 'room_code', 'status', 'min_players', 'max_players',
            'player_count', 'host_name', 'players', 'created_at', 'started_at',
        ]
        read_only_fields = fields

    def get_host_name(self, obj):
        host = obj.host_player
        return host.display_name if host else None


class GameRoomSummarySerializer(serializers.ModelSerializer):
    """Lightweight room info for listings."""
    player_count = serializers.IntegerField(read_only=True)
    host_name = serializers.SerializerMethodField()

    class Meta:
        model = GameRoom
        fields = ['id', 'room_code', 'status', 'player_count', 'max_players', 'host_name']
        read_only_fields = fields

    def get_host_name(self, obj):
        host = obj.host_player
        return host.display_name if host else None


class CreateRoomSerializer(serializers.Serializer):
    display_name = serializers.CharField(min_length=2, max_length=32)

    def validate_display_name(self, value):
        return value.strip()


class JoinRoomSerializer(serializers.Serializer):
    room_code = serializers.CharField(min_length=6, max_length=6)
    display_name = serializers.CharField(min_length=2, max_length=32)

    def validate_room_code(self, value):
        return value.strip().upper()

    def validate_display_name(self, value):
        return value.strip()
