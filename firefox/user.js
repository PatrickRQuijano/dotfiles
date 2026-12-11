// Firefox preferences, re-applied every time Firefox starts.
// Linked into the profile by ./install.sh.

// Let Firefox load chrome/userChrome.css and chrome/userContent.css
user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);
// Dark toolbars and dark websites where the site supports it
user_pref("browser.theme.toolbar-theme", 0);
user_pref("layout.css.prefers-color-scheme.content-override", 0);
// Offer "Compact" in the Customize Toolbar > Density menu
user_pref("browser.compactmode.show", true);
