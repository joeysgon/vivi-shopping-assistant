# Requirements Document

## Introduction

This document describes a set of small, targeted changes to the existing dashboard (spec `shopping-dashboard-ui`) and to the terminal app (spec `shopping-assistant-mvp`). It is not a redesign. The layout, colours and fonts stay as they are, unless a requirement below says otherwise.

The changes are:

1. The app gets the name **Vivi**, a subtitle and a logo.
2. The language buttons move to sit directly below the Assistant button.
3. A Light / Dark theme toggle is added.
4. Every product card gets its own action row: Mark as purchased, Ask the assistant about this, Edit, Remove.
5. Researched options can be marked as purchased, and the app remembers which specific product was bought.
6. Remove on a researched option hides that option.

Unchanged by this document: the research and verification code, the verdict thresholds, the existing API calls and their answers, and the existing data files. The only back end changes are small additions that old data and old API calls do not notice (new optional fields and new routes). They exist because requirements 5 and 6 need them, and they are listed in the design.

## Glossary

- **Vivi**: The new name of the app.
- **Dashboard_App**: The web interface (see `shopping-dashboard-ui`).
- **Terminal_App**: The chat in the terminal (see `shopping-assistant-mvp`).
- **Header**: The bar at the top of every Screen.
- **Nav_Bar**: The bar with the five tabs Home, Wishlist, Watch, Purchases and Assistant.
- **Language_Buttons**: The two buttons EN and NO that change the Language.
- **Theme**: The colour scheme of the Dashboard_App, either Light or Dark.
- **Theme_Toggle**: The one button that switches the Theme.
- **System_Theme**: The Light or Dark setting of the user's device, as reported by the browser through `prefers-color-scheme`.
- **Logo**: The Vivi logo, a shopping bag outline with a purple check mark, given as an SVG in the attached file.
- **Wishlist_Item**: A product on the wishlist, with the link the user shared first.
- **Reference_Product**: The product from the Wishlist_Item link. In a report it is the Option marked as the original.
- **Researched_Option**: An Option in a Saved_Report that is not the Reference_Product (an alternative).
- **Product_Card**: The box on the Item Screen that shows one Option, including the Reference_Product.
- **Action_Row**: The row of four actions shown at the top of a Product_Card: Mark as purchased, Ask the assistant about this, Edit and Remove.
- **Item_Header_Actions**: The Action_Row shown in the Item Screen header when the Wishlist_Item has no Saved_Report, so it has no Product_Card.
- **Hidden_Option**: A Researched_Option that the user removed from view with Remove.
- **Purchase_Record**: The saved record of a purchase (store, price, date and product).
- **Bought_Product**: The specific product named in a Purchase_Record: its own name, store, price and link.

## Requirements

### Requirement 1: The name Vivi, the subtitle and the logo

**User Story:** As a user, I want the app to be called Vivi and to show its logo, so that it feels like one product with its own identity.

#### Acceptance Criteria

1. THE Dashboard_App SHALL show the name "Vivi" in the Header and in the browser tab title, in both Languages.
2. THE Terminal_App SHALL show the name "Vivi" in its welcome message and in the title line of the printed report, in both Languages.
3. THE Dashboard_App SHALL show the welcome text of the empty Home screen with the name "Vivi".
4. THE Header SHALL show the subtitle directly under the name, in a smaller and lighter style than the name, with the text "Your shopping assistant" in English and "Din shoppingassistent" in Norwegian.
5. THE project SHALL store the Logo as the file `assets/vivi-logo.svg` in the static folder of the Dashboard_App, with the exact paths, shapes and colours given in the attached SVG.
6. THE Header SHALL show the Logo to the left of the name, between 36 and 40 pixels high.
7. THE Home empty state SHALL show the Logo at about 64 pixels high.
8. THE Dashboard_App SHALL draw the Logo as inline SVG, so that the bag outline uses `currentColor` and follows the text colour of the current Theme, while the check mark stays `#7C5CFF` in both Themes.
9. THE Dashboard_App SHALL draw the inline Logo with DOM functions and SHALL NOT use `innerHTML` or similar functions.
10. THE Logo SHALL keep its `role="img"` and an accessible name, and the name SHALL be translated into the current Language.
11. THE Dashboard_App SHALL use a favicon file made from the Logo as the browser tab icon.
12. THE favicon file SHALL draw the bag outline in dark grey in a Light browser and in near white in a Dark browser, because an icon file cannot use the page's text colour, and SHALL keep the check mark `#7C5CFF`.

### Requirement 2: Language buttons below the Assistant button

**User Story:** As a user, I want the language buttons next to the main navigation, so that they are easy to find.

#### Acceptance Criteria

1. THE Nav_Bar SHALL contain the Language_Buttons as a separate group placed directly below the Assistant tab.
2. WHERE the Nav_Bar is a side bar on a wide screen, THE Language_Buttons SHALL appear directly under the Assistant tab inside the side bar.
3. WHERE the Nav_Bar is a bar at the bottom of a narrow screen, THE Language_Buttons SHALL appear in a second row inside the bar, directly below the row of tabs.
4. THE Header SHALL NOT contain the Language_Buttons.
5. THE Language_Buttons SHALL keep their current behaviour, style, labels and accessible names, including `aria-pressed` on the active Language.
6. THE Dashboard_App SHALL keep the bottom Nav_Bar from covering page content, also with the second row.
7. THE Language_Buttons SHALL stay reachable from every Screen.

### Requirement 3: Light and Dark theme

**User Story:** As a user, I want a Light and a Dark mode with good contrast, so that I can read the app in any light.

#### Acceptance Criteria

1. THE Header SHALL contain one Theme_Toggle button.
2. THE Theme_Toggle SHALL have an icon and an accessible name that says which Theme it switches to, in the current Language, and SHALL show its state with `aria-pressed`.
3. WHEN the user presses the Theme_Toggle, THE Dashboard_App SHALL switch the page background, text, cards, borders, buttons, links, form fields, badges, banners, dialogs and the Logo outline together.
4. WHEN the Dashboard_App starts and the user has not made a choice, THE Dashboard_App SHALL use the System_Theme.
5. WHEN the user presses the Theme_Toggle, THE Dashboard_App SHALL save the choice in the browser's `localStorage` and SHALL use it after a reload.
6. THE Dashboard_App SHALL apply the saved or system Theme before the first screen is drawn, so that a reload does not flash the wrong Theme.
7. IF the browser blocks `localStorage`, THEN THE Dashboard_App SHALL still switch the Theme for the current visit and SHALL NOT show an error.
8. THE text and background pairs of the Dark Theme SHALL have a contrast ratio of at least 4.5 to 1, and so SHALL the pairs of the Light Theme.
9. THE Product_Card, the price text, the Budget_Fit text, the verdict badges, the stale and cut-short notes, the error boxes, the research banner and the dialogs SHALL stay readable in both Themes.
10. THE Dashboard_App SHALL NOT rely on colour alone in either Theme, and the verdict badges SHALL keep their icon and word.
11. THE Dashboard_App SHALL keep the existing Light colours, fonts and layout unchanged.
12. WHILE the user's device has `prefers-reduced-motion` set, THE Dashboard_App SHALL NOT animate the Theme change.

### Requirement 4: Actions on every product card

**User Story:** As a user, I want the actions on each product itself, so that I never have to scroll to the bottom to act on a product.

#### Acceptance Criteria

1. THE Item Screen SHALL show an Action_Row at the top of every Product_Card, for the Reference_Product and for every Researched_Option that is not hidden.
2. THE Action_Row SHALL contain, in this order: Mark as purchased, Ask the assistant about this, Edit and Remove.
3. THE Action_Row SHALL stay visible at the top of its card while the user scrolls that card, so that the user does not have to scroll to the bottom.
4. WHEN the Wishlist_Item has no Saved_Report, THE Item Screen SHALL show the Item_Header_Actions in the Item Screen header instead.
5. WHEN the Action_Row or the Item_Header_Actions is shown, THE Item Screen SHALL NOT show the old action buttons at the bottom of the page.
6. THE Reference_Product's Action_Row SHALL use the existing handlers for Mark as purchased, Ask the assistant about this, Edit and Remove without changing what they do.
7. WHEN the user presses Ask the assistant about this on a Researched_Option, THE Dashboard_App SHALL open the Assistant with the Wishlist_Item as context and with the input field filled with the name and store of that option, so that the user can add a question.
8. WHEN the user presses Edit on a Researched_Option, THE Item Screen SHALL open the same edit form as for the Wishlist_Item.
9. WHEN the user presses Remove on a Researched_Option, THE Dashboard_App SHALL ask for confirmation and then hide only that option, as described in Requirement 6.
10. WHEN the user presses Remove on the Reference_Product, THE Dashboard_App SHALL keep the existing behaviour of removing the whole Wishlist_Item after a confirmation.
11. THE Product_Card SHALL keep "Open in store" and "Hide details" (or "Show details") on every Option.
12. THE Action_Row buttons SHALL be at least 44 pixels high, SHALL work with the keyboard, SHALL have visible focus, and SHALL have labels in the current Language.
13. WHERE the Action_Row does not fit in one line on a narrow screen, THE Action_Row SHALL wrap onto a second line without hiding any action.
14. WHEN the Wishlist_Item is already purchased, THE Action_Row SHALL NOT offer Mark as purchased on any Product_Card.

### Requirement 5: Mark a researched option as purchased

**User Story:** As a shopper, I want to mark the exact product I bought, also when it is an alternative, so that my records show what I really own.

#### Acceptance Criteria

1. WHEN the user presses Mark as purchased on a Product_Card, THE Item Screen SHALL open the purchase form for that card's Option, with the store name and price filled in from that Option when its price is confirmed.
2. WHEN the purchase form is opened from a Researched_Option, THE purchase form SHALL show the name of that Option, so that the user sees which product is being recorded.
3. WHEN the user saves the purchase form, THE Dashboard_App SHALL save a Purchase_Record that contains the Bought_Product: the name, the store name, the price and the store link of the chosen Option.
4. THE Dashboard_App SHALL take the name and link of the Bought_Product from the saved report on the server, and SHALL NOT take them from text typed in the browser.
5. WHEN the Purchase_Record is saved, THE Dashboard_App SHALL set the status of the Wishlist_Item to purchased.
6. THE Dashboard_App SHALL keep the existing way of marking the Reference_Product as purchased working, and a Purchase_Record without a chosen Option SHALL still be accepted and SHALL name the Wishlist_Item as before.
7. IF the chosen Option does not exist in the Saved_Report or is a Hidden_Option, THEN THE Dashboard_App SHALL reject the purchase with a clear message in the current Language and SHALL NOT change any file.
8. IF the price, store name or date is invalid, THEN THE Dashboard_App SHALL show the same field messages as today and SHALL keep the other values.
9. WHEN a Purchase_Record is deleted, THE Dashboard_App SHALL set the Wishlist_Item back to active, as today.
10. THE Dashboard_App SHALL NOT make a purchase or any other external transaction for the user.
11. THE existing Purchase_Record files SHALL stay readable, and records without a store link or chosen Option SHALL display as before.

### Requirement 6: Remove an option from view

**User Story:** As a shopper, I want to remove an alternative that does not interest me, so that the page only shows what I care about.

#### Acceptance Criteria

1. WHEN the user confirms Remove on a Researched_Option, THE Dashboard_App SHALL mark it as a Hidden_Option in the Saved_Report of that Wishlist_Item and SHALL NOT delete the option's data.
2. THE Dashboard_App SHALL NOT show a Hidden_Option on the Item Screen.
3. THE Dashboard_App SHALL NOT use a Hidden_Option for the verdict, the best price, the Worth a look list, the recommended option shown to the user, or the context given to the Assistant.
4. WHERE the recommended option of a report is a Hidden_Option, THE Item Screen SHALL NOT show the recommendation text as if it applied to a visible option, and SHALL show a short note that the recommended option was hidden.
5. WHEN at least one option is hidden, THE Item Screen SHALL show a note with the number of hidden options and a button to show them again.
6. WHEN the user presses the button to show hidden options again, THE Dashboard_App SHALL show all Hidden_Options again.
7. WHEN a new Research_Job finishes for the Wishlist_Item, THE Dashboard_App SHALL start with no Hidden_Options, because the new Saved_Report replaces the old one.
8. THE Dashboard_App SHALL NOT allow Remove to hide the Reference_Product through this route.
9. THE saved reports that exist today SHALL stay readable, with no Hidden_Options.
10. IF the option number does not exist, THEN THE Dashboard_App SHALL return a clear error message and SHALL NOT change any file.

### Requirement 7: Purchased products are clearly shown

**User Story:** As a shopper, I want to see clearly which product I bought, so that I can find it again.

#### Acceptance Criteria

1. WHEN a Wishlist_Item is purchased, THE Wishlist Screen SHALL show a "Purchased" badge with an icon and a word on its row, and a line with the Bought_Product's name, store and price.
2. WHEN a Wishlist_Item is purchased, THE Item Screen SHALL show the Bought_Product's name, store, price and link, and SHALL mark the matching Product_Card with a "Purchased" badge.
3. THE Purchases Screen SHALL show the name of the Bought_Product on each record, together with the store and price as today.
4. WHEN a Purchase_Record has a store link, THE Purchases Screen SHALL offer a button that opens the link in a new browser tab with `rel="noopener noreferrer"`.
5. WHEN a Purchase_Record has no store link, THE Purchases Screen SHALL show the record as before.
6. THE Home Screen Purchased section SHALL show the Bought_Product's name.

### Requirement 8: Nothing else changes

**User Story:** As the owner of the app, I want only the listed changes, so that nothing that works breaks.

#### Acceptance Criteria

1. THE changes SHALL NOT alter the research code, the verification code, the verdict thresholds or the way prices are confirmed.
2. THE existing API routes SHALL keep their paths, methods, inputs and answers, and any addition SHALL be an optional input field, an extra field in an answer, or a new route.
3. THE existing data files SHALL stay valid and SHALL NOT be rewritten when the app starts or when a page is viewed.
4. THE existing tests SHALL keep passing after tests that check the old name or old texts are updated to the new name.
5. THE changes SHALL keep the Dashboard_App's safe-display rules: server and user text SHALL be shown with `textContent` only, and external links SHALL open in a new tab with `rel="noopener noreferrer"`.
6. THE changes SHALL keep both Languages complete, with the same keys and placeholders in English and Norwegian.
7. THE changes SHALL keep the terminal chat working.

### Requirement 9: Checking the result

**User Story:** As the user, I want proof that the changes work in both themes and both languages, so that I can trust them before I use or show the app.

#### Acceptance Criteria

1. THE automatic checks SHALL cover the new back end routes and fields, the contrast of every Dark and Light text pair, the presence of the Logo file and favicon, the absence of forbidden DOM functions, and the order of the Nav_Bar content.
2. THE automatic render check SHALL draw every Screen in both Languages and in both Themes and SHALL fail on empty text, "undefined", "[object Object]", raw text keys or missing placeholders.
3. THE automatic render check SHALL include an Item Screen with a Saved_Report, with a Researched_Option marked as purchased, and with a Hidden_Option.
4. THE final check SHALL start the Dashboard_App locally and print its address, `http://127.0.0.1:8000`.
5. THE README SHALL explain the new name, the Theme_Toggle, the new Action_Row, and hiding options, and SHALL include a short manual checklist for the user's own browser that covers both Themes and both Languages, the logo in the Header, the favicon and the empty Home screen, and marking a Researched_Option as purchased.
6. THE final report SHALL list every file that was changed.
