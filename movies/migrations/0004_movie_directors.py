from django.db import migrations, models


DIRECTOR_CREDITS = {
    ("Interstellar", 2014): "Christopher Nolan",
    ("Oppenheimer", 2023): "Christopher Nolan",
    ("Soul", 2020): "Pete Docter with co-director Kemp Powers",
    ("Home Alone", 1990): "Chris Columbus",
    ("Home Alone 2: Lost in New York", 1992): "Chris Columbus",
    ("Pirates of the Caribbean: The Curse of the Black Pearl", 2003): "Gore Verbinski",
    ("The Dark Knight", 2008): "Christopher Nolan",
    ("Unforgiven", 1992): "Clint Eastwood",
    ("Léon: The Professional", 1994): "Luc Besson",
    ("The Lion King", 1994): "Roger Allers and Rob Minkoff",
    ("Django Unchained", 2012): "Quentin Tarantino",
}


def credit_existing_movies(apps, schema_editor):
    movies = apps.get_model("movies", "Movie").objects.using(schema_editor.connection.alias)
    for (title, year), directors in DIRECTOR_CREDITS.items():
        movies.filter(title=title, release_year=year, directors="").update(directors=directors)


class Migration(migrations.Migration):
    dependencies = [
        ("movies", "0003_alter_movie_age_rating_alter_movie_category"),
    ]

    operations = [
        migrations.AddField(
            model_name="movie",
            name="directors",
            field=models.CharField(blank=True, max_length=240),
        ),
        migrations.RunPython(credit_existing_movies, reverse_code=migrations.RunPython.noop),
    ]
