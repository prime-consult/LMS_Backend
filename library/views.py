from django.contrib.auth.models import User
from django.db.models import Avg, Count
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import (
    AllowAny,
    IsAuthenticated,
    IsAuthenticatedOrReadOnly,
)
from rest_framework.response import Response
from rest_framework_jwt.authentication import JSONWebTokenAuthentication
from rest_framework_jwt.settings import api_settings
from rest_framework_jwt.views import JSONWebTokenAPIView

from .models import (
    AuthorModel,
    BookModel,
    CategoryModel,
    PublisherModel,
    FavoritesModel,
    ReviewModel,
)
from .serializers import (
    AuthorSerializer,
    BookSerializer,
    CategorySerializer,
    PublisherSerializer,
    RegisterSerializer,
    UserSerializer,
    FavoriteSerializer,
    ReviewSerializer,
)

jwt_payload_handler = api_settings.JWT_PAYLOAD_HANDLER
jwt_encode_handler = api_settings.JWT_ENCODE_HANDLER
jwt_decode_handler = api_settings.JWT_DECODE_HANDLER
jwt_get_username_from_payload = api_settings.JWT_PAYLOAD_GET_USERNAME_HANDLER


class AuthorView(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuthorSerializer
    queryset = AuthorModel.objects.all()
    filter_backends = (DjangoFilterBackend, SearchFilter)
    filterset_fields = ("name",)
    search_fields = ("name",)
    ordering = ("id",)


class BookView(viewsets.ReadOnlyModelViewSet):
    serializer_class = BookSerializer
    filter_backends = (DjangoFilterBackend, OrderingFilter, SearchFilter)
    filterset_fields = ("name", "author", "category", "publisher")
    ordering_fields = ("price", "name", "published_date", "store_amount", "pages")
    search_fields = ("name",)
    ordering = ("id",)

    def get_queryset(self):
        return BookModel.objects.all().annotate(
            rating_stats_average=Avg("reviews__rating"),
            rating_stats_count=Count("reviews", distinct=True),
        )



class CategoryView(viewsets.ReadOnlyModelViewSet):
    serializer_class = CategorySerializer
    queryset = CategoryModel.objects.all()
    filter_backends = (DjangoFilterBackend, SearchFilter)
    filterset_fields = ("name",)
    search_fields = ("name",)
    ordering = ("id",)


class PublisherView(viewsets.ReadOnlyModelViewSet):
    serializer_class = PublisherSerializer
    queryset = PublisherModel.objects.all()
    filter_backends = (DjangoFilterBackend, SearchFilter)
    filterset_fields = ("name",)
    search_fields = ("name",)
    ordering = ("id",)


class UserView(viewsets.ModelViewSet):
    permission_classes = (IsAuthenticated,)
    authentication_classes = (JSONWebTokenAuthentication,)
    serializer_class = UserSerializer
    pagination_class = None

    def get_queryset(self):
        return User.objects.all().filter(pk=self.request.user.id)


class RegisterView(viewsets.ModelViewSet):
    serializer_class = RegisterSerializer
    get_queryset = User.objects.all()
    permission_classes = (AllowAny,)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        payload = jwt_payload_handler(user)
        token = jwt_encode_handler(payload)
        return Response(
            data={
                "user": UserSerializer(user, context=self.get_serializer_context()).data,
                "token": token,
            }
        )

class FavoriteView(
    viewsets.ModelViewSet
):

    serializer_class = FavoriteSerializer
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = (IsAuthenticated,)
    pagination_class = None

    def get_queryset(self):
        return FavoritesModel.objects.all().filter(user=self.request.user.id)

    def perform_create(self, serializer):
        try:
            book = BookModel.objects.get(pk=self.request.data.get("book", -1))
        except BookModel.DoesNotExist:
            return Response(
                data={"detail": f"Book couldn't be found"}, status=status.HTTP_400_BAD_REQUEST
            )
        serializer.save(user=self.request.user, book=book)


    def delete(self, request):
        try:
            user = User.objects.get(pk=self.request.user.id)
        except:
            return Response(data={"detail": f"User {self.request.user.id} is not found"})
        
        try:
            book = BookModel.objects.get(pk=self.request.data.get("book", -1))
        except:
            return Response(data={"detail": f"Book is not found"})
        
        try:
            favorite = FavoritesModel.objects.get(user=user, book=book)
            favorite.delete(
                request.user
            )
            return Response(data={"detail": f"Success"})
        except FavoritesModel.DoesNotExist:
            return Response(data={"detail": f"Favorite is not found"})


class ReviewView(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    authentication_classes = (JSONWebTokenAuthentication,)
    filter_backends = (DjangoFilterBackend, OrderingFilter)
    filterset_fields = ("book", "rating", "user")
    ordering_fields = ("rating", "created_at")
    ordering = ("-created_at",)
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        return ReviewModel.objects.all().select_related("user", "book")

    def perform_create(self, serializer):
        book = serializer.validated_data["book"]
        existing = ReviewModel.objects.filter(
            user=self.request.user, book=book
        ).first()
        if existing:
            existing.rating = serializer.validated_data["rating"]
            existing.comment = serializer.validated_data.get("comment", "")
            existing.save()
            serializer.instance = existing
            return
        serializer.save(user=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(
            ReviewSerializer(serializer.instance, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED,
        )


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    return Response(
        {
            "status": "ok",
            "service": "LMS_Backend",
            "owner": "prime-consult",
        }
    )
