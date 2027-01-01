package be.hershalpandya.appforkids;

/** One screen of the app, from the profile chooser to the end of a game. */
enum Screen {
  CHOOSER,
  PARENTS,
  AVATAR_PICKER,
  HOME,
  CATALOGUE,
  CARNET,
  SERIES,
  FILTERS,
  FILTER_YEAR,
  FILTER_SUBJECT,
  FILTER_TOPIC,
  /** Waiting for a game's sound, before the game opens. */
  SOUND,
  INSTRUCTIONS,
  ROUND,
  COMPLETE;

  /** A screen of one game, from its instructions to its end. */
  boolean isGame() {
    return this == INSTRUCTIONS || this == ROUND || this == COMPLETE;
  }

  /** Where Back goes from here; null leaves the app. The chooser also lets go of the child. */
  Screen back() {
    switch (this) {
      case CHOOSER:
        return null;
      case PARENTS:
      case HOME:
      case CATALOGUE:
        return CHOOSER;
      case FILTER_YEAR:
      case FILTER_SUBJECT:
      case FILTER_TOPIC:
        return FILTERS;
      case CARNET:
      case SERIES:
        return CATALOGUE;
      default:
        return CATALOGUE;
    }
  }
}
