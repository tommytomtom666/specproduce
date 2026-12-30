from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("studio", "0003_changes")]

    operations = [
        migrations.AddField(model_name="version", name="to_accept", field=models.BooleanField(
            default=False, help_text="Notes, larger change, uploaded or rewritten code: counts only once the user has accepted it, see changes.py")),
    ]
