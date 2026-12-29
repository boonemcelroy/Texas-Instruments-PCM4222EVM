/* Artwork and display font, compiled into the plug-in. Needs a compiler with #embed (clang 19 or later). */
const unsigned char kArt00[] = {
#embed "../art/out/box_00.jpg"
};
const unsigned int kArt00Size = sizeof kArt00;
const unsigned char kArt01[] = {
#embed "../art/out/box_01.jpg"
};
const unsigned int kArt01Size = sizeof kArt01;
const unsigned char kFont[] = {
#embed "../art/fonts/ShareTechMono-Regular.ttf"
};
const unsigned int kFontSize = sizeof kFont;
