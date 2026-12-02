from django.contrib import admin

from apps.medicines.models import Medicine, MedicineBatch, MedicineCategory

admin.site.register(MedicineCategory)
admin.site.register(Medicine)
admin.site.register(MedicineBatch)
