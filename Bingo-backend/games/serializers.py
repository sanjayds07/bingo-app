from rest_framework import serializers
from .models import GameSession, PlayerBoard, GameMove, GameResult


class PlayerBoardSerializer(serializers.ModelSerializer):
    player_id = serializers.CharField(source='player.id', read_only=True)
    player_name = serializers.CharField(source='player.display_name', read_only=True)

    class Meta:
        model = PlayerBoard
        fields = [
            'id', 'player_id', 'player_name',
            'board_data', 'marked_numbers', 'completed_lines',
            'bingo_progress', 'updated_at',
        ]
        read_only_fields = fields


class PlayerBoardPublicSerializer(serializers.ModelSerializer):
    """Expose only public info about other players' boards."""
    player_id = serializers.CharField(source='player.id', read_only=True)
    player_name = serializers.CharField(source='player.display_name', read_only=True)
    is_connected = serializers.BooleanField(source='player.is_connected', read_only=True)

    class Meta:
        model = PlayerBoard
        fields = ['player_id', 'player_name', 'is_connected', 'bingo_progress']
        read_only_fields = fields


class GameSessionSerializer(serializers.ModelSerializer):
    room_code = serializers.CharField(source='room.room_code', read_only=True)
    current_turn_player_name = serializers.SerializerMethodField()

    class Meta:
        model = GameSession
        fields = [
            'id', 'room_code', 'status', 'turn_number',
            'selected_numbers', 'current_turn_player_name',
            'started_at', 'ended_at',
        ]
        read_only_fields = fields

    def get_current_turn_player_name(self, obj):
        if obj.current_turn_player:
            return obj.current_turn_player.display_name
        return None


class GameMoveSerializer(serializers.ModelSerializer):
    player_name = serializers.CharField(source='player.display_name', read_only=True)

    class Meta:
        model = GameMove
        fields = ['id', 'player_name', 'selected_number', 'turn_number', 'created_at']
        read_only_fields = fields


class SelectNumberSerializer(serializers.Serializer):
    number = serializers.IntegerField(min_value=1, max_value=25)


class StartGuestGameSerializer(serializers.Serializer):
    display_name = serializers.CharField(min_length=2, max_length=32)
    game_mode = serializers.ChoiceField(choices=['VS_COMPUTER'])

    def validate_display_name(self, value):
        if value.strip().casefold() == 'computer':
            raise serializers.ValidationError('Choose a different name for computer mode.')
        return value.strip()
