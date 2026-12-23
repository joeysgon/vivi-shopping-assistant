# Requirements Document

## Introduction

This document describes the first web interface (UI) for the Personal Shopping Assistant. It sits on top of the terminal MVP that already exists in the `shopping-assistant-mvp` spec: the same wishlist file, the same research engine, the same English and Norwegian texts.

The UI is a personal purchasing dashboard, not a shop. The Home screen answers three questions at once:

1. What am I planning to buy?
2. Which products are currently worth buying?
3. What have I already purchased?

The UI runs on the user's own computer and opens in a web browser. It is designed for a phone screen first and also works on a laptop. It does not need a cloud deployment, a user account or a database server.

Out of scope for this first UI (the design must stay open for them): user registration and login, cloud deployment, daily price monitoring, price history charts, "buy now or wait" advice, notifications, receipt upload and the Digital Receipt Vault, manuals and YouTube help, image upload of a wanted product, and the Discover tab from the product vision. The terminal chat keeps working next to the UI.

## Glossary

- **Dashboard_App**: The whole web application described in this document.
- **Web_Server**: The part of the Dashboard_App that runs on the user's computer, serves the pages and answers the browser.
- **Screen**: One page of the Dashboard_App: Home, Wishlist, Item, Add Item, Purchases or Assistant.
- **Nav_Bar**: The bar with the five main tabs: Home, Wishlist, Watch, Purchases and Assistant.
- **Wishlist_Item**: A product on the wishlist, as defined in the `shopping-assistant-mvp` spec.
- **Research_Engine**: The existing Research_Agent, store page checks and report logic from the `shopping-assistant-mvp` spec.
- **Research_Job**: One run of the Research_Engine for one Wishlist_Item, started from the Dashboard_App.
- **Saved_Report**: The last finished Comparison_Report for a Wishlist_Item, saved locally with its date and time.
- **Option_Card**: The box that shows one Option (the user's product or an Alternative) with the same fields as the Comparison_Report.
- **Verdict**: A short status for a Wishlist_Item based on its Saved_Report, one of: Good moment, At budget, Close, Wait, Not researched.
- **Worth_A_Look_Item**: A Wishlist_Item whose Saved_Report has at least one Option with a confirmed price that fits the budget.
- **Purchase_Record**: A record that the user bought a Wishlist_Item, with the store, date and price the user typed in.
- **Assistant_Chat**: The chat screen where the user asks questions about the wishlist and researched items in plain language.
- **Language**: English or Norwegian (bokmål), as defined in the `shopping-assistant-mvp` spec.
- **Price_Label**: The text next to a price that says when it was checked and whether it was confirmed on the store page.
- **Data_Folder**: The local folder where the wishlist, Saved_Reports, Purchase_Records and preferences are stored.

## Requirements

### Requirement 1: Run the dashboard locally

**User Story:** As a beginner, I want to start the web app with one command and open it in my browser, so that I can use it without any cloud setup.

#### Acceptance Criteria

1. THE Dashboard_App SHALL start with one documented command and print the local web address to open.
2. THE Web_Server SHALL accept connections only from the user's own computer by default.
3. THE Dashboard_App SHALL use the same `.env` settings, AWS credentials method and Data_Folder as the terminal MVP.
4. THE Dashboard_App SHALL NOT require a login, a cloud service or a database server.
5. IF a required setting is missing, THEN THE Dashboard_App SHALL print the name of the missing setting and exit with a clear message.
6. THE Dashboard_App SHALL NOT send secret values such as AWS keys to the browser.

### Requirement 2: Home screen

**User Story:** As a shopper, I want one home screen that shows what I plan to buy, what is worth buying now and what I already bought, so that I know where I stand in a few seconds.

#### Acceptance Criteria

1. THE Home Screen SHALL show three sections in this order: Worth a look now, Planning and Purchased.
2. THE Planning section SHALL show at most 3 Wishlist_Items with their name, budget in NOK, best known confirmed price and Verdict, and a link to see all.
3. THE Worth a look now section SHALL show each Worth_A_Look_Item with its name, the Option that fits the budget, its price and a short reason.
4. IF there is no Worth_A_Look_Item, THEN THE Home Screen SHALL show one calm line saying that nothing needs attention.
5. THE Purchased section SHALL show at most 3 Purchase_Records with product, store and date, and the total spent in the current year in NOK.
6. IF there are no Wishlist_Items, THEN THE Home Screen SHALL show a welcome message and one button to add the first product.
7. THE Home Screen SHALL show a button to add a product that stays visible while scrolling.
8. THE Home Screen SHALL read all its data from the Data_Folder and SHALL work without starting a Research_Job.

### Requirement 3: Add a product

**User Story:** As a shopper, I want to add a product in a few simple steps, so that adding is quick on a phone.

#### Acceptance Criteria

1. THE Add Item Screen SHALL ask for the name, product link and budget in NOK, and optionally requirements, Priority and Timeline, in three short steps.
2. THE Add Item Screen SHALL apply the same validation rules as the terminal MVP for name, link, budget, Priority and Timeline.
3. IF a value is invalid, THEN THE Add Item Screen SHALL show a message next to that field in the current Language and keep the other values.
4. WHEN the user saves a valid product, THE Dashboard_App SHALL store it in the same wishlist file as the terminal MVP.
5. WHEN a product is saved, THE Dashboard_App SHALL offer to start research for it now.
6. WHERE the user wants to describe a product without a link, THE Add Item Screen SHALL NOT be required to support it in this version.

### Requirement 4: Wishlist screen

**User Story:** As a shopper, I want to see and manage all my wishlist items, so that I can pick one to research or edit.

#### Acceptance Criteria

1. THE Wishlist Screen SHALL list every Wishlist_Item with name, budget in NOK, Priority, Timeline and Verdict.
2. THE Wishlist Screen SHALL let the user sort the list by Priority or by creation time.
3. WHEN the user opens a Wishlist_Item, THE Dashboard_App SHALL show its Item Screen.
4. THE Item Screen SHALL let the user edit the name, link, budget, requirements, Priority and Timeline, using the same validation as the Add Item Screen.
5. THE Item Screen SHALL let the user remove a Wishlist_Item after a confirmation step.
6. IF the wishlist file cannot be read, THEN THE Dashboard_App SHALL show a clear error message, leave the file unchanged and keep the rest of the Dashboard_App running.

### Requirement 5: Research from the dashboard

**User Story:** As a shopper, I want to start research from the screen and see progress, so that I know the app is working.

#### Acceptance Criteria

1. THE Item Screen SHALL show a button that starts a Research_Job for that Wishlist_Item.
2. WHILE a Research_Job is running, THE Item Screen SHALL show progress lines, one for each search and page read, in the current Language.
3. WHILE a Research_Job is running, THE Dashboard_App SHALL let the user leave the Item Screen and use other Screens.
4. THE Dashboard_App SHALL run at most one Research_Job at a time and SHALL tell the user when another is already running.
5. WHEN a Research_Job finishes, THE Dashboard_App SHALL save the Saved_Report with its date and time in the Data_Folder.
6. WHEN a Research_Job finishes while the user is on another Screen, THE Dashboard_App SHALL show a short message with a link to the result.
7. IF a Research_Job fails, THEN THE Item Screen SHALL show the clear error message from the Research_Engine and keep the previous Saved_Report.
8. THE Research_Job SHALL use the same time limit, page read limit and search limit as the terminal MVP.
9. WHEN a Saved_Report was cut short by a limit, THE Item Screen SHALL say so.
10. WHEN the user starts research again for a Wishlist_Item, THE Dashboard_App SHALL replace its Saved_Report only when the new Research_Job finishes successfully.

### Requirement 6: Item screen with comparison

**User Story:** As a shopper, I want the item page to show a verdict, the options side by side and a recommendation, so that I can decide quickly.

#### Acceptance Criteria

1. THE Item Screen SHALL show, from top to bottom: the Verdict card, the price strip, the Option_Cards, the requirements, and the recommendation.
2. THE Verdict card SHALL show the Verdict with one or two sentences of reason and the note that this is advice and not a promise of future prices.
3. THE price strip SHALL show the best confirmed price, the budget and a progress bar of how close the price is to the budget.
4. THE Item Screen SHALL show one Option_Card for each Option with its name, price, store name, Budget_Fit, top pro, top con and a button that opens the store link in a new browser tab.
5. WHEN the user opens an Option_Card, THE Item Screen SHALL show all pros and cons, the reason it is worth considering, whether it is better value, and the stock and delivery information when known.
6. THE Option_Card SHALL mark the product from the user's link as "Your product".
7. THE Item Screen SHALL show the recommendation as the last block of the comparison.
8. THE Item Screen SHALL show the Price_Label on every price.
9. IF an Option's price is not confirmed on its store page, THEN THE Option_Card SHALL show the price as unknown with a short explanation.
10. IF the Wishlist_Item has no Saved_Report, THEN THE Item Screen SHALL show the Verdict "Not researched" and a button to start research.
11. THE Dashboard_App SHALL compute Budget_Fit and Verdict in code from the Saved_Report and SHALL NOT take them from the AI's text.

### Requirement 7: Verdict rules

**User Story:** As a shopper, I want clear and honest status labels, so that I can trust them.

#### Acceptance Criteria

1. WHEN a Wishlist_Item has no Saved_Report, THE Dashboard_App SHALL set its Verdict to Not researched.
2. WHEN the lowest confirmed price among all Options is at least 15 percent below the budget, THE Dashboard_App SHALL set the Verdict to Good moment.
3. WHEN the lowest confirmed price is less than or equal to the budget and not at least 15 percent below it, THE Dashboard_App SHALL set the Verdict to At budget.
4. WHEN the lowest confirmed price is above the budget by no more than 10 percent, THE Dashboard_App SHALL set the Verdict to Close.
5. WHEN the lowest confirmed price is more than 10 percent above the budget, THE Dashboard_App SHALL set the Verdict to Wait.
6. IF no Option has a confirmed price, THEN THE Dashboard_App SHALL set the Verdict to Wait and the reason SHALL say that no price could be confirmed.
7. THE Dashboard_App SHALL NOT claim in any text that a price will fall or rise in the future.
8. THE Dashboard_App SHALL show each Verdict with a word and an icon, and SHALL NOT rely on colour alone.

### Requirement 8: Worth a look now

**User Story:** As a shopper, I want the app to point out the items worth my attention, so that I do not have to open every item.

#### Acceptance Criteria

1. THE Dashboard_App SHALL treat a Wishlist_Item as a Worth_A_Look_Item when at least one Option in its Saved_Report has a confirmed price that is less than or equal to the budget.
2. THE Home Screen SHALL sort Worth_A_Look_Items by Priority first and by how far the price is below the budget second.
3. THE Worth a look now section SHALL name the Option that fits the budget and show the Price_Label.
4. WHEN a Wishlist_Item has a Purchase_Record, THE Dashboard_App SHALL NOT list it as a Worth_A_Look_Item.

### Requirement 9: Mark as purchased

**User Story:** As a shopper, I want to mark an item as bought and note the price, so that my purchases are listed in one place.

#### Acceptance Criteria

1. THE Item Screen SHALL offer a button to mark the Wishlist_Item as purchased.
2. WHEN the user marks an item as purchased, THE Dashboard_App SHALL ask for the store name, the price in NOK and the purchase date, and SHALL pre-fill them from the Saved_Report when possible.
3. IF the price is not a number greater than zero or the date is not a valid date, THEN THE Dashboard_App SHALL tell the user and ask again.
4. WHEN the user confirms, THE Dashboard_App SHALL save a Purchase_Record and set the Wishlist_Item status to purchased.
5. THE Purchases Screen SHALL list all Purchase_Records with product, store, date and price, newest first, and the total spent per year in NOK.
6. THE Purchases Screen SHALL let the user search by product name and filter by store.
7. THE Purchases Screen SHALL let the user correct or delete a Purchase_Record after a confirmation step, and deleting SHALL set the Wishlist_Item back to active.
8. THE Dashboard_App SHALL NOT make a purchase or any other external transaction for the user.
9. WHERE a Purchase_Record exists, THE Purchases Screen SHALL leave room for a receipt in a later version and SHALL NOT ask for a receipt in this version.

### Requirement 10: Assistant chat

**User Story:** As a shopper, I want to ask questions about my wishlist in plain language, so that I get answers without reading every report.

#### Acceptance Criteria

1. THE Assistant_Chat SHALL let the user type a question and show the answer in the chat.
2. THE Assistant_Chat SHALL show context chips at the top that name what the assistant knows about, for example "All wishlist" or one item name.
3. WHEN the user opens the Assistant_Chat from an Item Screen, THE Assistant_Chat SHALL start with that item as context.
4. THE Assistant_Chat SHALL answer using the Wishlist_Items, Saved_Reports and Purchase_Records from the Data_Folder.
5. THE Assistant_Chat SHALL use only prices, links and facts that are in those saved data, and SHALL say when it does not know.
6. IF the user asks for new research on an item, THEN THE Assistant_Chat SHALL offer a button to start a Research_Job and SHALL NOT start one without the user pressing it.
7. THE Assistant_Chat SHALL answer in the current Language.
8. THE Assistant_Chat SHALL show suggested questions for the current context.
9. IF the AI model cannot be reached, THEN THE Assistant_Chat SHALL show the same helpful message as the terminal MVP and keep the Dashboard_App running.
10. THE Assistant_Chat SHALL NOT have any tool that buys, orders or sends anything.

### Requirement 11: Navigation and watch tab

**User Story:** As a phone user, I want simple navigation, so that I can reach every screen with one thumb.

#### Acceptance Criteria

1. THE Nav_Bar SHALL show five tabs in this order: Home, Wishlist, Watch, Purchases and Assistant.
2. THE Nav_Bar SHALL stay at the bottom of the screen on a phone and SHALL appear as a side bar on a wide screen.
3. THE Nav_Bar SHALL mark the current tab with an icon and a word.
4. THE Watch Screen SHALL show a short message that price monitoring is planned for a later version and SHALL list the Wishlist_Items with the date of their last Saved_Report.
5. THE Dashboard_App SHALL keep the current Screen when the browser page is reloaded.

### Requirement 12: English and Norwegian

**User Story:** As a user in Norway, I want to switch the whole app between English and Norwegian, so that I can read it in my own language.

#### Acceptance Criteria

1. THE Dashboard_App SHALL provide every label, message, button and heading in English and Norwegian.
2. THE Dashboard_App SHALL show a language switch that is reachable from every Screen.
3. WHEN the user changes the Language, THE Dashboard_App SHALL change all visible text without losing entered form values.
4. THE Dashboard_App SHALL save the chosen Language in the same preference file as the terminal MVP.
5. THE Dashboard_App SHALL write the Research_Engine's answers and the Assistant_Chat answers in the current Language.
6. THE Dashboard_App SHALL show prices as "7 670 kr" in both Languages.
7. WHEN a Saved_Report was written in another Language than the current one, THE Item Screen SHALL show a note and a button to research again in the current Language.

### Requirement 13: Honest numbers and trust

**User Story:** As a shopper, I want to see where every price comes from and when it was checked, so that I can trust the app.

#### Acceptance Criteria

1. THE Dashboard_App SHALL show the Price_Label next to every price, with the check time or the words "not confirmed".
2. THE Dashboard_App SHALL NOT show a price that was not read from a store page.
3. WHEN a Saved_Report is older than 3 days, THE Dashboard_App SHALL show an amber "checked N days ago" label on its prices and a button to refresh.
4. THE Dashboard_App SHALL show a note on each report that prices may have changed since the check time.
5. THE Dashboard_App SHALL open store links only when the user presses a button, and in a new browser tab.
6. THE Dashboard_App SHALL show an Option's store name next to its link, so that the user sees where the link goes.

### Requirement 14: Look, feel and accessibility

**User Story:** As a user, I want a calm and readable interface, so that using it feels like a personal finance app.

#### Acceptance Criteria

1. THE Dashboard_App SHALL use a neutral background, white cards and one accent colour, and SHALL use colour only to show status.
2. THE Dashboard_App SHALL NOT use red for "expensive".
3. THE Dashboard_App SHALL work on screen widths from 360 pixels to wide laptop screens without sideways scrolling.
4. THE Dashboard_App SHALL make every button and tab at least 44 pixels high.
5. THE Dashboard_App SHALL keep text contrast at a ratio of at least 4.5 to 1.
6. THE Dashboard_App SHALL be usable with a keyboard and SHALL give every button, field and icon a text label for screen readers.
7. THE Dashboard_App SHALL show an empty state with a clear next step for every list that can be empty.
8. WHILE data is loading, THE Dashboard_App SHALL show a loading message and SHALL NOT show an empty list.
9. IF a request fails, THEN THE Dashboard_App SHALL show a clear message and a way to try again, and SHALL NOT show a blank page.

### Requirement 15: Safe and simple code

**User Story:** As a beginner, I want small, commented code that I can understand and grow later, so that I can add price history and more later.

#### Acceptance Criteria

1. THE Dashboard_App SHALL reuse the Research_Engine, Wishlist_Store, validation and texts of the terminal MVP and SHALL NOT copy them.
2. THE Dashboard_App SHALL keep storage separate from the Web_Server and the screens, so that a database can replace the files later.
3. THE Dashboard_App SHALL store every price with a currency code and every Saved_Report with its creation time, so that price history can be added later.
4. THE Dashboard_App SHALL keep the code in a small number of short files with comments in plain English.
5. THE Web_Server SHALL escape all text from users and from web pages before showing it, so that page content cannot run as code in the browser.
6. THE Web_Server SHALL check every value that comes from the browser with the same rules as the terminal MVP.
7. THE project SHALL include an updated README that explains how to start the Dashboard_App and what each Screen does.
8. THE Dashboard_App SHALL keep the terminal chat working without change.
