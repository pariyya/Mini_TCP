import os

with open("sample.bin", "wb") as file:
    file.write(os.urandom(512000))

print("sample.bin created successfully!")