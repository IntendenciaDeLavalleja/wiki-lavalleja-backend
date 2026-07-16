"""Category and Tag management services."""
import re
import unicodedata
from app.extensions import db
from app.models.category import Category
from app.models.tag import Tag
from app.models.article import Article
from app.utils.logging_helper import log_activity


DEFAULT_CATEGORY_EMOJI = "🗂️"

# Curated, deliberately finite catalogue. Keeping this server-side guarantees
# every category icon renders consistently in the admin panel and public UI.
CATEGORY_EMOJI_OPTIONS = (
    {"emoji": "🗂️", "label": "Archivo general"},
    {"emoji": "📚", "label": "Biblioteca"},
    {"emoji": "📖", "label": "Literatura"},
    {"emoji": "📝", "label": "Documentos"},
    {"emoji": "🏛️", "label": "Patrimonio"},
    {"emoji": "🏰", "label": "Historia"},
    {"emoji": "⚔️", "label": "Independencia"},
    {"emoji": "🕰️", "label": "Cronología"},
    {"emoji": "📜", "label": "Archivo histórico"},
    {"emoji": "🗺️", "label": "Mapas"},
    {"emoji": "📍", "label": "Lugares"},
    {"emoji": "🏘️", "label": "Barrios"},
    {"emoji": "🛣️", "label": "Calles"},
    {"emoji": "🚂", "label": "Transporte"},
    {"emoji": "🌉", "label": "Infraestructura"},
    {"emoji": "🌳", "label": "Naturaleza"},
    {"emoji": "⛰️", "label": "Sierras"},
    {"emoji": "🌿", "label": "Flora"},
    {"emoji": "🐎", "label": "Tradición rural"},
    {"emoji": "🌾", "label": "Campo"},
    {"emoji": "👤", "label": "Personajes"},
    {"emoji": "👥", "label": "Comunidad"},
    {"emoji": "👩", "label": "Mujeres"},
    {"emoji": "🧑‍🏫", "label": "Educación"},
    {"emoji": "🎓", "label": "Conocimiento"},
    {"emoji": "🎭", "label": "Teatro"},
    {"emoji": "🎨", "label": "Artes visuales"},
    {"emoji": "🎵", "label": "Música"},
    {"emoji": "🎬", "label": "Cine"},
    {"emoji": "📷", "label": "Fotografía"},
    {"emoji": "📰", "label": "Prensa"},
    {"emoji": "🗣️", "label": "Memoria oral"},
    {"emoji": "🏟️", "label": "Deporte"},
    {"emoji": "⚽", "label": "Fútbol"},
    {"emoji": "🏥", "label": "Salud"},
    {"emoji": "⛪", "label": "Religión"},
    {"emoji": "🕊️", "label": "Paz y memoria"},
    {"emoji": "⚖️", "label": "Instituciones"},
    {"emoji": "🏫", "label": "Escuelas"},
    {"emoji": "🏢", "label": "Ciudad"},
    {"emoji": "🏠", "label": "Arquitectura"},
    {"emoji": "💡", "label": "Innovación"},
    {"emoji": "🧭", "label": "Exploración"},
    {"emoji": "🔎", "label": "Investigación"},
    {"emoji": "🧪", "label": "Ciencia"},
    {"emoji": "🌎", "label": "Territorio"},
    {"emoji": "☀️", "label": "Paisaje"},
    {"emoji": "🌙", "label": "Nocturno"},
    {"emoji": "🔥", "label": "Hechos destacados"},
    {"emoji": "⭐", "label": "Destacados"},
    {"emoji": "💬", "label": "Relatos"},
    {"emoji": "🤝", "label": "Asociaciones"},
    {"emoji": "🏆", "label": "Reconocimientos"},
    {"emoji": "🎉", "label": "Fiestas"},
    {"emoji": "🍽️", "label": "Gastronomía"},
    {"emoji": "🧉", "label": "Costumbres"},
    {"emoji": "🧵", "label": "Oficios"},
    {"emoji": "🛍️", "label": "Comercio"},
    {"emoji": "🌈", "label": "Diversidad"},
    {"emoji": "❤️", "label": "Identidad"},
)
CATEGORY_EMOJIS = frozenset(option["emoji"] for option in CATEGORY_EMOJI_OPTIONS)
_DEFAULT_EMOJI_BY_SLUG = {
    "independencia": "⚔️",
    "fundacion-de-minas": "🏛️",
    "literatura": "📖",
    "literatura-y-educacion": "🎓",
}


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    text = re.sub(r"[\s]+", "-", text)
    text = re.sub(r"-+", "-", text)
    return text.strip("-")


def default_category_emoji(name: str) -> str:
    """Return a meaningful default without exposing presentation config to env."""
    return _DEFAULT_EMOJI_BY_SLUG.get(slugify(name or ""), DEFAULT_CATEGORY_EMOJI)


def normalize_category_emoji(emoji: str | None, *, category_name: str = "") -> str:
    """Validate an emoji selected by the category editor."""
    selected = (emoji or "").strip() or default_category_emoji(category_name)
    if selected not in CATEGORY_EMOJIS:
        raise ValueError("El emoji seleccionado no pertenece al catálogo permitido.")
    return selected


def normalize_tag_name(name: str | None) -> str:
    """Remove accidental display wrappers before a tag reaches persistence."""
    normalized = (name or "").strip()
    wrapper = re.compile(r"^<\s*tag\s+(.+?)\s*>$", re.IGNORECASE)
    while match := wrapper.match(normalized):
        normalized = match.group(1).strip()
    return normalized


class CategoryService:
    @staticmethod
    def list_all():
        return Category.query.order_by(Category.sort_order, Category.name).all()

    @staticmethod
    def list_active():
        return Category.query.filter_by(is_active=True).order_by(Category.sort_order, Category.name).all()

    @staticmethod
    def get(slug_or_id):
        if isinstance(slug_or_id, int) or (isinstance(slug_or_id, str) and slug_or_id.isdigit()):
            return Category.query.get(int(slug_or_id))
        return Category.query.filter_by(slug=slug_or_id).first()

    @staticmethod
    def create(name, description=None, sort_order=0, is_active=True, emoji=None, user=None):
        name = (name or "").strip()
        if not name:
            raise ValueError("El nombre de la categoría es obligatorio.")
        slug = slugify(name)
        base_slug = slug
        counter = 1
        while Category.query.filter_by(slug=slug).first():
            slug = f"{base_slug}-{counter}"
            counter += 1

        cat = Category(
            name=name,
            slug=slug,
            description=description,
            sort_order=sort_order,
            is_active=is_active,
            emoji=normalize_category_emoji(emoji, category_name=name),
        )
        db.session.add(cat)
        db.session.commit()
        log_activity(action="CATEGORY_CREATE", details=f"Categoría creada: {cat.name}", user=user)
        return cat

    @staticmethod
    def update(cat: Category, data: dict, user=None):
        if "name" in data:
            name = (data["name"] or "").strip()
            if not name:
                raise ValueError("El nombre de la categoría es obligatorio.")
            if name != cat.name:
                slug = slugify(name)
                base_slug = slug
                counter = 1
                while Category.query.filter(Category.slug == slug, Category.id != cat.id).first():
                    slug = f"{base_slug}-{counter}"
                    counter += 1
                cat.name = name
                cat.slug = slug
        if "description" in data:
            cat.description = data["description"]
        if "emoji" in data:
            cat.emoji = normalize_category_emoji(data["emoji"], category_name=cat.name)
        if "sortOrder" in data:
            cat.sort_order = data["sortOrder"]
        if "isActive" in data:
            cat.is_active = data["isActive"]
        db.session.commit()
        log_activity(action="CATEGORY_UPDATE", details=f"Categoría actualizada: {cat.name}", user=user)
        return cat

    @staticmethod
    def delete(cat: Category, user=None):
        count = Article.query.filter_by(category_id=cat.id, deleted_at=None).count()
        if count > 0:
            raise ValueError("No se puede eliminar una categoría con artículos asociados.")
        name = cat.name
        db.session.delete(cat)
        db.session.commit()
        log_activity(action="CATEGORY_DELETE", details=f"Categoría eliminada: {name}", user=user)


class TagService:
    @staticmethod
    def list_all():
        return Tag.query.order_by(Tag.name).all()

    @staticmethod
    def get_or_create(name: str) -> Tag:
        name = normalize_tag_name(name)
        if not name:
            raise ValueError("El nombre de la etiqueta es obligatorio.")
        slug = slugify(name)
        tag = Tag.query.filter_by(slug=slug).first()
        if not tag:
            tag = Tag(name=name, slug=slug)
            db.session.add(tag)
            db.session.flush()
        return tag

    @staticmethod
    def create(name, user=None):
        tag = TagService.get_or_create(name)
        db.session.commit()
        log_activity(action="TAG_CREATE", details=f"Etiqueta creada: {tag.name}", user=user)
        return tag

    @staticmethod
    def delete(tag: Tag, user=None):
        name = tag.name
        db.session.delete(tag)
        db.session.commit()
        log_activity(action="TAG_DELETE", details=f"Etiqueta eliminada: {name}", user=user)
