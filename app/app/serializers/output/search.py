from rest_framework import serializers
from app.models.user import User
from app.models.scam import ScamRecord


class SearchOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField(format='hex')
    entity_type = serializers.ChoiceField(choices=('user', 'contact'))
    name = serializers.CharField()
    phone_number = serializers.CharField()
    is_registered = serializers.BooleanField()
    spammed_by_count = serializers.IntegerField()
    match_score = serializers.IntegerField()


class SearchDetailsUserOutputSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    spammed_by_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id',
            'first_name',
            'last_name',
            'full_name',
            'spammed_by_count',
            'email',
            'phone_number',
        )

    def get_spammed_by_count(self, obj: User):
        if hasattr(obj, "spammed_by_count"):
            return obj.spammed_by_count
        return ScamRecord.objects.filter(phone_number=obj.phone_number).count()

    def get_full_name(self, obj: User):
        return obj.get_full_name()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context.get('include_email', False):
            data['email'] = None
        return data
