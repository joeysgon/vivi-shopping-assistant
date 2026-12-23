# Requirements Document

## Introduction

This document describes the first small version (MVP) of a Personal Shopping Assistant for the Norwegian market.

The user adds a product to a wishlist. The wishlist entry has a name, a product link, a budget in NOK and the user's requirements. An AI agent then researches the product, finds at least 3 alternatives sold in Norway, compares them, and ends with a short recommendation.

The MVP runs on the user's own computer as a simple chat in the terminal. It uses Python managed with uv, the Strands Agents SDK, and a Claude model on Amazon Bedrock in region eu-central-1. The wishlist is saved in a local JSON file. Secret keys are kept in a `.env` file and never in the code.

This MVP is "Phase 1" of a larger product vision (an agentic shopping and price intelligence assistant for Norway). The larger vision is kept in mind only so the design can grow later.

Out of scope for the MVP (the design must stay open for them, but they are NOT built now): user registration (the MVP has one local user), daily price monitoring, price history and charts, "buy now or wait" advice, purchasing priority planning across the whole Wishlist, notifications, image upload of a wanted product, receipt upload and the Digital Receipt Vault, manuals and YouTube help, several agents working together, AgentCore deployment, and any website.

## Glossary

- **Shopping_Assistant**: The whole terminal application described in this document.
- **Chat_Interface**: The part of the Shopping_Assistant that reads the user's typed messages in the terminal and prints replies.
- **Wishlist**: The list of products the user wants to buy.
- **Wishlist_Item**: One entry in the Wishlist. It has a name, a product link, a budget in NOK and requirements.
- **Wishlist_Store**: The part of the Shopping_Assistant that saves and loads the Wishlist in a local JSON file.
- **Research_Agent**: The AI agent built with the Strands Agents SDK that researches a Wishlist_Item. It uses a Claude model on Amazon Bedrock in region eu-central-1.
- **Search_Tool**: The tool the Research_Agent uses to search the web and read web pages.
- **Free_Search_Provider**: A web search service that needs no payment and no paid plan.
- **Paid_Service**: Any service that costs money to use, other than Amazon Bedrock.
- **Option**: A product the Research_Agent reports on. It is either the product from the Wishlist_Item link or an Alternative.
- **Alternative**: A product different from the one in the Wishlist_Item link, sold in Norway, that could meet the user's requirements.
- **Comparison_Report**: The result shown to the user. It lists every Option with its details and ends with a Recommendation.
- **Recommendation**: A short text saying which Option to pick and why.
- **Budget_Fit**: A clear yes or no saying whether an Option's price in NOK is within the Wishlist_Item budget.
- **Env_File**: The local `.env` file that holds configuration and secret values.
- **Essential_Requirement**: A need in the Wishlist_Item requirements that a product must meet to be useful to the user, for example a minimum size or a needed feature.
- **Price_Check_Time**: The date and time when the Shopping_Assistant downloaded an Option's Store_Page. It is recorded by the program, not written by the AI.
- **Store_Page**: The product page on the website of a store that sells the product, where the user can buy it.
- **Price_Comparison_Site**: A website that lists prices from many stores but does not sell the product itself, for example Prisjakt or PriceRunner.
- **Page_Log**: The program's record of every page the Search_Tool read during one research run, with the page address, the final address after redirects, the full page text and the download time.
- **Confirmed_Price**: A price that the program found written on the Option's Store_Page text in the Page_Log.
- **Language**: The language used for the Chat_Interface and the Research_Agent's answers, either English or Norwegian (bokmål).
- **Priority**: How soon or how much the user wants the product, one of Low, Medium or High.
- **Timeline**: When the user plans to buy, one of ASAP, within 3 months, within 6 months or no rush.

## Requirements

### Requirement 1: Add a product to the wishlist

**User Story:** As a shopper, I want to add a product to my wishlist with its link, budget and requirements, so that the assistant knows what I am looking for.

#### Acceptance Criteria

1. WHEN the user asks the Chat_Interface to add a product, THE Chat_Interface SHALL ask for a name, a product link, a budget in NOK and requirements.
2. WHEN the user has provided all four values, THE Wishlist_Store SHALL save a new Wishlist_Item containing them.
3. WHEN a Wishlist_Item is saved, THE Wishlist_Store SHALL give it a unique id.
4. IF the product link is not a valid http or https web address, THEN THE Chat_Interface SHALL tell the user the link is invalid and ask for it again.
5. IF the budget is not a number greater than zero, THEN THE Chat_Interface SHALL tell the user the budget is invalid and ask for it again.
6. IF the name is empty, THEN THE Chat_Interface SHALL tell the user a name is required and ask for it again.
7. THE Chat_Interface SHALL accept empty requirements and store them as an empty text.
8. WHEN the user adds a product, THE Chat_Interface SHALL offer an optional Priority and an optional Timeline.
9. IF the user gives no Priority, THEN THE Wishlist_Store SHALL store Medium.
10. IF the user gives no Timeline, THEN THE Wishlist_Store SHALL store no rush.
11. IF the user gives a Priority or Timeline that is not in the allowed list, THEN THE Chat_Interface SHALL show the allowed values and ask again.

### Requirement 2: Save and load the wishlist locally

**User Story:** As a shopper, I want my wishlist saved in a simple local file, so that it is still there the next time I start the assistant.

#### Acceptance Criteria

1. THE Wishlist_Store SHALL save the Wishlist in a single local JSON file.
2. WHEN the Shopping_Assistant starts, THE Wishlist_Store SHALL load the Wishlist from the JSON file.
3. IF the JSON file does not exist, THEN THE Wishlist_Store SHALL start with an empty Wishlist and create the file on the first save.
4. IF the JSON file cannot be read as valid JSON, THEN THE Wishlist_Store SHALL leave the file unchanged and report a clear error to the user.
5. WHEN a Wishlist_Item is saved and the Wishlist is loaded again, THE Wishlist_Store SHALL return an equal Wishlist_Item.
6. THE Wishlist_Store SHALL store each Wishlist_Item with its id, name, link, budget in NOK, requirements, Priority, Timeline, status and creation time.
7. WHEN a Wishlist_Item is created, THE Wishlist_Store SHALL set its status to active.

### Requirement 3: View the wishlist

**User Story:** As a shopper, I want to see what is on my wishlist, so that I can choose which product to research.

#### Acceptance Criteria

1. WHEN the user asks to see the Wishlist, THE Chat_Interface SHALL print each Wishlist_Item with its number, name, budget in NOK, Priority and Timeline.
2. IF the Wishlist is empty, THEN THE Chat_Interface SHALL tell the user the Wishlist is empty and explain how to add a product.

### Requirement 4: Research a wishlist item

**User Story:** As a shopper, I want the assistant to research my product, so that I do not have to search the shops myself.

#### Acceptance Criteria

1. WHEN the user asks to research a Wishlist_Item, THE Research_Agent SHALL receive the item's name, link, budget and requirements.
2. WHEN researching, THE Research_Agent SHALL read the product page at the Wishlist_Item link using the Search_Tool.
3. WHEN researching, THE Research_Agent SHALL search for products sold in Norway that match the Wishlist_Item requirements.
4. WHEN the research is finished, THE Research_Agent SHALL return the product from the Wishlist_Item link and at least 3 Alternatives, each sold by a store in Norway.
5. THE Research_Agent SHALL use only prices in NOK taken from the store pages it found.
6. IF the Research_Agent cannot find a price in NOK for an Option, THEN THE Research_Agent SHALL mark the price as unknown and not invent a price.
7. IF the Research_Agent finds fewer than 3 Alternatives, THEN THE Research_Agent SHALL say how many it found and why the rest could not be found.
8. WHILE the Research_Agent is working, THE Chat_Interface SHALL show a message that research is in progress.
9. WHEN searching, THE Research_Agent SHALL prefer Norwegian stores, for example Elkjøp, Power, Komplett, NetOnNet, IKEA and JYSK, and SHALL use Price_Comparison_Sites only to find which stores sell a product.
10. THE Research_Agent SHALL NOT include an Alternative that fails an Essential_Requirement.
11. THE Research_Agent SHALL NOT invent prices, stock status, discounts, specifications or links, and SHALL only report information it found on a page it read.
12. WHEN the stock status or delivery cost is shown on a store page, THE Research_Agent SHALL include it for that Option.
13. IF the Research_Agent finds no Alternative that meets the Essential_Requirements, THEN THE Research_Agent SHALL say so and SHALL NOT invent Alternatives.

### Requirement 5: Show the comparison for each option

**User Story:** As a shopper, I want the same details for every option, so that I can compare them easily.

#### Acceptance Criteria

1. THE Comparison_Report SHALL show, for each Option, the product name, the price in NOK, the store name, the store link, the pros, the cons and the Budget_Fit.
2. WHEN an Option's price in NOK is less than or equal to the Wishlist_Item budget, THE Comparison_Report SHALL show Budget_Fit as yes.
3. WHEN an Option's price in NOK is greater than the Wishlist_Item budget, THE Comparison_Report SHALL show Budget_Fit as no.
4. WHEN an Option's price is unknown, THE Comparison_Report SHALL show Budget_Fit as unknown.
5. THE Comparison_Report SHALL mark which Option is the product from the Wishlist_Item link.
6. THE Comparison_Report SHALL show each Option's pros and cons in relation to the Wishlist_Item requirements.
7. THE Comparison_Report SHALL show the Price_Check_Time for each Option that has a known price.
8. THE Comparison_Report SHALL state that prices were read from the store page at the Price_Check_Time and may have changed since.
9. THE Comparison_Report SHALL explain, for each Alternative, in one or two sentences why it is worth considering compared with the product from the Wishlist_Item link.
10. THE Comparison_Report SHALL say, for each Alternative, whether it offers better value for money than the product from the Wishlist_Item link.
11. WHEN stock status or delivery cost was found for an Option, THE Comparison_Report SHALL show it.

### Requirement 6: End with a recommendation

**User Story:** As a shopper, I want a short recommendation, so that I know what to buy without reading everything twice.

#### Acceptance Criteria

1. THE Comparison_Report SHALL end with one Recommendation.
2. THE Recommendation SHALL name exactly one Option and give the reasons for the choice.
3. THE Recommendation SHALL be no longer than 5 sentences.
4. WHERE at least one Option has a Budget_Fit of yes, THE Recommendation SHALL name an Option with a Budget_Fit of yes.
5. IF no Option has a Budget_Fit of yes, THEN THE Recommendation SHALL say that no Option fits the budget and name the closest Option.

### Requirement 7: Terminal chat

**User Story:** As a beginner, I want a simple chat in the terminal, so that I can use the assistant without a website.

#### Acceptance Criteria

1. WHEN the user starts the Shopping_Assistant from the terminal, THE Chat_Interface SHALL print a short welcome message listing the available commands.
2. THE Chat_Interface SHALL support commands to add a product, list the Wishlist, research a Wishlist_Item and quit.
3. WHEN the user types the quit command, THE Chat_Interface SHALL end the program.
4. IF the user types an unknown command, THEN THE Chat_Interface SHALL print a short help message and continue.
5. IF the Research_Agent fails during research, THEN THE Chat_Interface SHALL print a clear error message and return to the chat without closing the program.

### Requirement 8: Model and runtime

**User Story:** As a learner of AWS AgentCore, I want to use the tools from the workshop, so that I can reuse what I learned.

#### Acceptance Criteria

1. THE Shopping_Assistant SHALL be written in Python and use uv to manage the project and its dependencies.
2. THE Research_Agent SHALL be built with the Strands Agents SDK.
3. THE Research_Agent SHALL call a Claude model on Amazon Bedrock in region eu-central-1.
4. THE Shopping_Assistant SHALL read the Bedrock model id from the Env_File and use a documented default when none is set.
5. IF the Bedrock call fails because of missing credentials or missing model access, THEN THE Shopping_Assistant SHALL print a message explaining what to check.
6. THE Shopping_Assistant SHALL run on the user's computer and SHALL NOT require a cloud deployment.

### Requirement 9: Free web search

**User Story:** As a shopper on a budget, I want a free web search, so that I do not pay for extra services.

#### Acceptance Criteria

1. THE Search_Tool SHALL use a Free_Search_Provider.
2. THE Shopping_Assistant SHALL NOT use any Paid_Service until the user has approved it in the conversation.
3. WHEN the Free_Search_Provider returns no results or an error, THE Search_Tool SHALL return a clear message to the Research_Agent and SHALL NOT stop the program.

### Requirement 10: Secrets and configuration

**User Story:** As a careful developer, I want no secret keys in my code, so that I do not leak them by mistake.

#### Acceptance Criteria

1. THE Shopping_Assistant SHALL read configuration and secret values from the Env_File.
2. THE Shopping_Assistant SHALL NOT contain secret keys in any source file.
3. THE project SHALL list the Env_File in `.gitignore`.
4. THE project SHALL include an `.env.example` file that shows the needed names and no real values.
5. IF a required setting is missing from the Env_File, THEN THE Shopping_Assistant SHALL print the name of the missing setting and exit with a clear message.

### Requirement 11: Simple code that can grow

**User Story:** As a beginner, I want small and clearly commented code, so that I can understand it and add features later.

#### Acceptance Criteria

1. THE Shopping_Assistant SHALL keep the code in a small number of short files, each with one clear job.
2. THE Shopping_Assistant SHALL include comments in plain English that explain what each file and function does.
3. THE Wishlist_Store SHALL keep Wishlist_Item storage separate from the Chat_Interface and the Research_Agent, so that the storage can be replaced later.
4. THE Research_Agent SHALL receive its Search_Tool as a replaceable part, so that more tools can be added later.
5. THE project SHALL include a short README that explains the setup and how to run the Shopping_Assistant.
6. THE Shopping_Assistant SHALL store every price together with its currency code, with NOK as the default, so that other currencies can be added later.
7. THE Shopping_Assistant SHALL keep all user-facing text in one place, with one version per Language.
8. THE Shopping_Assistant SHALL NOT make a purchase or any other external transaction for the user.

### Requirement 12: Links go to the store where the user can buy

**User Story:** As a shopper, I want every link to open the store page where I can buy the product, so that I do not land on another comparison site.

#### Acceptance Criteria

1. THE Research_Agent SHALL give, for each Option, a store link that is the Store_Page of the store named for that Option.
2. IF an Option's store link points to a Price_Comparison_Site, THEN THE Shopping_Assistant SHALL treat it as a problem and ask the Research_Agent to replace it with a Store_Page.
3. IF an Option's store link was not read during the research run, THEN THE Shopping_Assistant SHALL treat it as a problem and ask the Research_Agent to read the Store_Page.
4. THE Shopping_Assistant SHALL keep the list of known Price_Comparison_Sites in one place in the code, so that it can be extended.
5. WHEN the user's own product link redirects to a Store_Page, THE Shopping_Assistant SHALL accept either the original address or the final address as read.

### Requirement 13: Prices and check times that the program confirms

**User Story:** As a shopper, I want prices that really appear on the store page and a real check time, so that I can trust the report.

#### Acceptance Criteria

1. WHEN the Search_Tool reads a page, THE Shopping_Assistant SHALL record it in the Page_Log with the page address, the final address, the full page text and the download time.
2. WHEN a research run starts, THE Shopping_Assistant SHALL start with an empty Page_Log.
3. THE Shopping_Assistant SHALL set each Option's Price_Check_Time from the Page_Log download time of its Store_Page and SHALL ignore any time written by the Research_Agent.
4. WHEN an Option's price appears in its Store_Page text in the Page_Log, THE Shopping_Assistant SHALL mark the price as a Confirmed_Price.
5. IF an Option's price does not appear in its Store_Page text, THEN THE Comparison_Report SHALL show the price as unknown with a short note that it could not be confirmed on the store page, and SHALL show Budget_Fit as unknown.
6. THE Shopping_Assistant SHALL recognise common Norwegian price formats, for example "7 670", "7670", "7.670", "7 670,-" and "7 670,00".
7. THE Shopping_Assistant SHALL check prices against the full page text, also when the text given to the Research_Agent was shortened.

### Requirement 15: Prices with øre are confirmed

**User Story:** As a shopper, I want a correct price with øre, such as 7 669,90, to be confirmed on the store page, so that good prices are not shown as unknown.

#### Acceptance Criteria

1. WHEN an Option's price has øre, THE Shopping_Assistant SHALL confirm it when the store page text contains the price with its øre in a common format, for example "7 669,90" or "7669.90".
2. WHEN an Option's price has øre, THE Shopping_Assistant SHALL also confirm it when the store page text contains the price rounded down or rounded up to whole kroner, in any format from Requirement 13.6.
3. THE Shopping_Assistant SHALL NOT confirm a price that differs from every number on the store page by one krone or more after rounding.

### Requirement 16: Research that finishes in reasonable time

**User Story:** As a shopper, I want the research to finish in a few minutes and show what it is doing, so that I do not wait for 20 minutes without knowing why.

#### Acceptance Criteria

1. THE Shopping_Assistant SHALL stop a research run that lasts longer than a time limit of 6 minutes by default.
2. THE Shopping_Assistant SHALL allow at most 20 page reads and at most 25 web searches in one research run by default.
3. WHEN a limit is reached, THE Search_Tool SHALL tell the Research_Agent to finish with what it has, and the Comparison_Report SHALL say that the research was cut short.
4. WHEN the time limit is reached before any result exists, THE Chat_Interface SHALL print a clear message and return to the chat.
5. WHILE the Research_Agent is working, THE Chat_Interface SHALL print one short line for each search and page read, in the current Language.
6. THE Shopping_Assistant SHALL read the limits from the Env_File settings `RESEARCH_TIME_LIMIT_SECONDS`, `RESEARCH_MAX_PAGE_READS` and `RESEARCH_MAX_SEARCHES`, and use the defaults when they are not set.
7. THE Shopping_Assistant SHALL give each page download a timeout of 15 seconds.
8. WHEN a research run ends, THE Chat_Interface SHALL print how long it took.

### Requirement 14: English and Norwegian

**User Story:** As a user in Norway, I want to choose English or Norwegian for the chat and the answers, so that I can read everything in the language I prefer.

#### Acceptance Criteria

1. THE Shopping_Assistant SHALL support two Languages: English and Norwegian (bokmål).
2. THE Shopping_Assistant SHALL read the default Language from the Env_File setting `LANGUAGE`, with English as the default when it is not set.
3. WHEN the user types `language en` or `language no`, THE Chat_Interface SHALL switch to that Language and confirm the change in the new Language.
4. WHEN the user changes the Language, THE Shopping_Assistant SHALL save the choice in a local file and use it the next time it starts.
5. THE Chat_Interface SHALL show every message, prompt, label and report heading in the current Language.
6. WHEN the Research_Agent researches a Wishlist_Item, THE Research_Agent SHALL write pros, cons, notes, explanations and the Recommendation in the current Language, and SHALL keep product and store names unchanged.
7. THE Chat_Interface SHALL accept the same command words in both Languages.
8. THE Chat_Interface SHALL accept Priority and Timeline answers in either Language and SHALL store them in one fixed form.
9. THE Shopping_Assistant SHALL provide every user-facing text in both Languages, with the same placeholders.
10. IF the user types a Language that is not supported, THEN THE Chat_Interface SHALL show the supported Languages and keep the current one.
