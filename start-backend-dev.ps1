# Start Django backend with MongoDB disabled
$env:DISABLE_MONGODB = '1'
$env:PYTHONUNBUFFERED = '1'

Push-Location backend
python manage.py runserver 8000

Pop-Location
