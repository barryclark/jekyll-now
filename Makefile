.PHONY: update serve build clean

# Rebuild the generated site into public/
update: build

build:
	hugo --minify --cleanDestinationDir

serve:
	hugo server -D

clean:
	rm -rf public resources/_gen
