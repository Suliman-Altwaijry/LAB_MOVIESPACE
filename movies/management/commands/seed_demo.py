from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from actors.models import Actor
from movies.catalog_data import ACTOR_PHOTOS, ACTORS, DIRECTOR_CREDITS, FILMS
from movies.models import Movie, MovieImage


LEGACY_FEATURED = {
    "The Last Transmission": "transmission.webp",
    "Breakwater": "breakwater.webp",
    "The Red Line": "red-line.webp",
    "Summer Mile": "summer-mile.webp",
    "Night Orchard": "night-orchard.webp",
}
LEGACY_AVATARS = {
    "Maya Nasser": "maya.webp",
    "Jordan Ellis": "jordan.webp",
    "Hana Park": "hana.webp",
    "Sami Haddad": "sami.webp",
}


class Command(BaseCommand):
    help = "Load the bundled MovieSpace film catalog."

    def add_arguments(self, parser):
        parser.add_argument(
            "--replace-original-demo", action="store_true",
            help="Replace the original five fictional demo titles and their unused demo actors.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        replace_demo = options["replace_original_demo"]
        if Movie.objects.exists() and not replace_demo:
            self.stdout.write("The catalog already contains movies.")
            return

        root = Path(settings.MEDIA_ROOT, "catalog")
        files = [root / "portraits" / name for name in ACTOR_PHOTOS.values()]
        for slug, *_ in FILMS:
            files.append(root / f"{slug}-featured.webp")
            files.extend(root / f"{slug}-{index}.webp" for index in range(1, 5))
        for asset in files:
            if not asset.is_file():
                raise CommandError(f"Missing catalog asset {asset.relative_to(root)}.")

        if replace_demo:
            for title, filename in LEGACY_FEATURED.items():
                Movie.objects.filter(title=title, featured_image=f"movies/featured/{filename}").delete()
            for name, filename in LEGACY_AVATARS.items():
                Actor.objects.filter(name=name, avatar=f"actors/{filename}", movies__isnull=True).delete()

        cast = {}
        for name, (bio, placeholder) in ACTORS.items():
            actor = Actor.objects.filter(name=name).first()
            if actor is None:
                actor = Actor.objects.create(name=name, bio=bio, avatar_placeholder=placeholder)
            if name in ACTOR_PHOTOS and not actor.avatar:
                actor.avatar = f"catalog/portraits/{ACTOR_PHOTOS[name]}"
                actor.save(update_fields=["avatar"])
            cast[name] = actor

        added = 0
        for slug, title, year, category, rating, description, credits, stills in FILMS:
            if Movie.objects.filter(title=title, release_year=year).exists():
                continue
            movie = Movie(
                title=title,
                release_year=year,
                category=category,
                age_rating=rating,
                description=description,
                directors=DIRECTOR_CREDITS[(title, year)],
                featured_image=f"catalog/{slug}-featured.webp",
            )
            movie.save()
            movie.cast.set(cast[name] for name in credits)
            for index, alt_text in enumerate(stills, start=1):
                MovieImage.objects.create(movie=movie, alt_text=alt_text, image=f"catalog/{slug}-{index}.webp")
            added += 1

        self.stdout.write(self.style.SUCCESS(f"Added {added} featured films."))
