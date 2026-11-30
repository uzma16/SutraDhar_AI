from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email", "role", "created_at", "is_staff"]
        read_only_fields = ["id", "created_at", "is_staff"]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(choices=User.Role.choices, required=False)

    class Meta:
        model = User
        fields = ["username", "email", "password", "role"]

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return value

    def validate_role(self, value):
        request = self.context.get("request")
        requester = getattr(request, "user", None)
        if value == User.Role.ADMIN and not (
            requester and requester.is_authenticated and requester.is_admin_role
        ):
            raise serializers.ValidationError("Only an admin can create admin accounts.")
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["email", "role"]
        read_only_fields = ["role"]

    def validate_role(self, value):
        request = self.context.get("request")
        if request and request.user.is_admin_role:
            return value
        raise serializers.ValidationError("Only an admin can change roles.")