# Requirements Document

## Introduction

This document adds receipts to Vivi. After the user marks a product as purchased, the user can attach a copy of the receipt: a PDF, a photo or a screenshot. The user can then view it, download it, replace it and delete it.

This first version does not read the receipt with AI. The file is stored as it is, on the user's own computer, next to the other Vivi data. Nothing is sent to Amazon Bedrock or to any other service.

This document changes one earlier rule: requirement 9.9 of the `shopping-dashboard-ui` spec said the app should not ask for a receipt in that version. That rule is replaced by the requirements below.

Out of scope for this version (the design must stay open for them): reading the receipt with AI, searching inside receipts, filtering by receipt contents, more than one file per purchase, and receipts for purchases that are not on the wishlist.

## Glossary

- **Vivi**: The dashboard and terminal app described in the earlier specs.
- **Purchase_Record**: The saved record of a purchase: product, store, price, date and the Wishlist_Item it belongs to.
- **Receipt**: One file attached to one Purchase_Record.
- **Receipt_File**: The stored copy of the uploaded file on the user's computer.
- **Receipt_Info**: The facts Vivi keeps about a Receipt: the original file name, the file type, the size in bytes and the upload time.
- **Allowed_Type**: One of the file types Vivi accepts: PDF, JPEG, PNG and WebP.
- **Size_Limit**: The largest file Vivi accepts, 10 MB by default.
- **Receipt_Folder**: The folder `data/receipts/` inside the user's Data_Folder, where Receipt_Files are stored.
- **Data_Folder**: The local folder where Vivi stores its data, as defined in the earlier specs.
- **Purchases_Screen**: The screen that lists all Purchase_Records.
- **Item_Screen**: The screen of one Wishlist_Item.

## Requirements

### Requirement 1: Attach a receipt to a purchase

**User Story:** As a shopper, I want to attach a copy of my receipt to a purchase, so that I can find it when something goes wrong with the product.

#### Acceptance Criteria

1. THE Purchases_Screen SHALL show an "Add receipt" button on every Purchase_Record that has no Receipt.
2. WHEN the user marks a product as purchased, THE Dashboard_App SHALL offer to add a receipt right away, and SHALL let the user skip this step and add the receipt later.
3. WHEN the user chooses a file, THE Dashboard_App SHALL upload it and attach it to that Purchase_Record.
4. THE Dashboard_App SHALL accept only Allowed_Types, and SHALL decide the type from the file's contents and not only from its name or the type the browser reports.
5. IF the file is not an Allowed_Type, THEN THE Dashboard_App SHALL refuse it, SHALL name the allowed types in the current Language, and SHALL store nothing.
6. IF the file is larger than the Size_Limit or is empty, THEN THE Dashboard_App SHALL refuse it with a clear message that states the limit, and SHALL store nothing.
7. WHEN a Receipt is attached, THE Dashboard_App SHALL save the Receipt_Info with the Purchase_Record.
8. WHILE a file is uploading, THE Dashboard_App SHALL show that the upload is in progress and SHALL prevent a second upload for the same Purchase_Record.
9. IF the upload fails, THEN THE Dashboard_App SHALL show a clear message and a way to try again, and SHALL leave any earlier Receipt unchanged.
10. THE Dashboard_App SHALL allow at most one Receipt per Purchase_Record.

### Requirement 2: See that a receipt exists

**User Story:** As a shopper, I want to see at a glance which purchases have a receipt, so that I know which ones are still missing.

#### Acceptance Criteria

1. THE Purchases_Screen SHALL show a "Receipt saved" badge, with an icon and a word, on every Purchase_Record that has a Receipt.
2. THE Purchases_Screen SHALL show the original file name, the file type and the size of each Receipt.
3. THE Home Screen Purchased section SHALL show the "Receipt saved" badge or an "Add receipt" link on each Purchase_Record it shows.
4. WHEN a Wishlist_Item is purchased, THE Item_Screen SHALL show whether its Purchase_Record has a Receipt, and SHALL offer the same receipt actions as the Purchases_Screen.

### Requirement 3: View and download a receipt

**User Story:** As a shopper, I want to open and download my receipt, so that I can show it to a store or keep a copy.

#### Acceptance Criteria

1. WHEN the user presses "View receipt", THE Dashboard_App SHALL open the Receipt in a new browser tab.
2. WHEN the user presses "Download receipt", THE Dashboard_App SHALL give the browser the file with its original file name.
3. THE Dashboard_App SHALL return the Receipt_File with the same bytes that were uploaded.
4. THE Dashboard_App SHALL send each Receipt_File with its own Allowed_Type, and SHALL tell the browser not to guess another type.
5. THE Dashboard_App SHALL NOT let a Receipt_File run as a web page or as a script in the browser.
6. IF the Receipt_File is missing from the Receipt_Folder, THEN THE Dashboard_App SHALL show a clear message, SHALL keep the Purchase_Record, and SHALL offer to add the receipt again.

### Requirement 4: Replace and delete a receipt

**User Story:** As a shopper, I want to replace a wrong receipt or delete it, so that my records stay correct.

#### Acceptance Criteria

1. THE Dashboard_App SHALL offer "Replace receipt" and "Delete receipt" for every Purchase_Record that has a Receipt.
2. WHEN the user replaces a Receipt, THE Dashboard_App SHALL remove the old Receipt_File only after the new file is stored successfully.
3. WHEN the user confirms "Delete receipt", THE Dashboard_App SHALL remove the Receipt_File and the Receipt_Info, and SHALL keep the Purchase_Record.
4. THE Dashboard_App SHALL ask for confirmation before deleting a Receipt.
5. WHEN the user deletes a Purchase_Record that has a Receipt, THE Dashboard_App SHALL say in the confirmation that the receipt is deleted too, and SHALL remove the Receipt_File.
6. WHEN the user removes a Wishlist_Item whose purchase has a Receipt, THE Dashboard_App SHALL keep the Purchase_Record and its Receipt, as purchases are kept today.

### Requirement 5: Keep the files private and safe

**User Story:** As a careful user, I want my receipts to stay on my computer, so that nobody else can see them.

#### Acceptance Criteria

1. THE Dashboard_App SHALL store every Receipt_File in the Receipt_Folder on the user's computer.
2. THE Dashboard_App SHALL NOT send a Receipt_File or its contents to Amazon Bedrock, to the Assistant_Chat or to any other service.
3. THE Dashboard_App SHALL name each Receipt_File with a name that Vivi creates, and SHALL NOT use the uploaded file name as a path.
4. THE Dashboard_App SHALL only read and write Receipt_Files inside the Receipt_Folder, whatever name or path the browser sends.
5. THE project SHALL list the Receipt_Folder in `.gitignore`, so that receipts are never pushed to GitHub.
6. THE Dashboard_App SHALL show the original file name only as text, with `textContent`.
7. THE Dashboard_App SHALL accept receipt requests only from the user's own computer, with the same local-only rule as the other routes.
8. THE Dashboard_App SHALL save the Receipt_File and the Receipt_Info so that an interrupted upload never leaves a Receipt_Info that points to a missing or half-written file.

### Requirement 6: Existing data keeps working

**User Story:** As the owner of the app, I want my current purchases to keep working, so that nothing I already saved is lost.

#### Acceptance Criteria

1. THE Dashboard_App SHALL load every existing Purchase_Record without a Receipt as before.
2. THE existing purchase routes SHALL keep their paths, inputs and answers, and SHALL only gain extra fields that describe the Receipt.
3. THE Dashboard_App SHALL NOT rewrite the data files when a page is viewed.
4. THE Terminal_App SHALL keep working without change.

### Requirement 7: Languages, themes and accessibility

**User Story:** As a user, I want the receipt features to look and work like the rest of Vivi, so that the app feels consistent.

#### Acceptance Criteria

1. THE Dashboard_App SHALL show every receipt label, button and message in English and Norwegian, with the same keys and placeholders.
2. THE receipt badges, buttons and messages SHALL stay readable in the Light and the Dark Theme, with a contrast ratio of at least 4.5 to 1.
3. THE file picker SHALL have a visible label, SHALL work with the keyboard, and SHALL be at least 44 pixels high.
4. THE Dashboard_App SHALL show the file size in a readable form, for example "1.2 MB" or "1,2 MB" in Norwegian.
5. THE receipt features SHALL NOT rely on colour alone, and the "Receipt saved" badge SHALL have an icon and a word.

### Requirement 8: Checking the result

**User Story:** As the user, I want proof that receipts work, so that I can trust the feature before I use it.

#### Acceptance Criteria

1. THE automatic checks SHALL cover upload, type and size checks, view, download, replace, delete, deleting a purchase with a receipt, a missing file, and old purchase records.
2. THE automatic checks SHALL include tricks such as a file with a wrong name, a file whose contents do not match its name, an HTML or SVG file renamed to look like a picture, and a file name with a path in it.
3. THE automatic render check SHALL draw the Purchases_Screen, the Item_Screen and the Home Screen with and without receipts, in both Languages and both Themes.
4. THE README SHALL explain how to add, view, download, replace and delete a receipt, which file types and sizes are allowed, and where the files are stored.
5. THE final check SHALL start the dashboard locally, give the address, and list every file that was changed.
