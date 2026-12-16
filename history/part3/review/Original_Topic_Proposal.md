### 1. What is the project idea or focus?

The project idea/focus is to design a hybrid database that allows automotive dealerships under an ownership group(s) to connect information collected across their different locations. We are interested in the problem that involves dealerships maintaining their own customer, inventory, service, and transaction records, where the same customer or vehicle, for example, can appear in different systems without those records necessarily being associated with each other.

An example of this is how someone might purchase a used vehicle at one dealership, bring it to a different location for maintenance a few months later, and eventually trade it in at a third. The problem lies within the possibility that each location may have their own record of the customer and vehicle and it may be difficult to piece together what happened across those interactions, especially if any information was entered differently or the vehicle's inventory record was recreated after being transferred. LotLink would connect these records so dealerships can retrieve the relevant history while still being able to retrace record history from differing locations.

This is not an entirely new dealership management system, but rather aims to explore how information from existing dealership operations could be connected without losing the original records or the history associated with them.

### 2. Why this project idea:

### We selected this topic because we wanted to find an industry that faces similar struggles of information overload to the insurance industry example as well as one that we have witnessed in our lives. In our personal experience, dealerships handle a considerable amount of information through their daily operations, sometimes we have noticed issues with information connection when a dealership expands to multiple locations that may not have started with the same systems. Here’s an example: a sales department might have its own customer records, while a service department maintains a separate history of repairs, and even within the same dealership group these records may not always be connected.

There is a possibility that larger dealership groups may already use integrated software for these operations, so we find that our system may address challenges smaller businesses might face more often if they were using a combination of local databases, spreadsheets, or different software depending on the location. However, that is not to say it isn’t applicable to larger dealerships or automotive companies, like Tesla. 

Another reason is that we thought this topic would give us several database design problems to work through. A customer may interact with several dealerships over time, while the same vehicle could be transferred between locations, sold, and later traded back into the group, or even have maintenance across different locations. With such a problem, we would probably need to differentiate the vehicle itself from its individual inventory and transaction records as changing vehicle location should not mean losing the information from its earlier history.

Finally, an important aspect of an industry relevant to this type of project is the need to rely on external data - like how insurance companies collect outside data on cancer for risk mitigation purposes. A lot of recalls happen yearly, not just on parts of a car, but sometimes the whole car itself. Dealerships need to know this type of information so that they can trace it within their own vehicles and maybe pull certain cars off the lots - if need be. Thus, the similarity in the two compelled us further to select this industry. 

### 3. How do we plan to design and implement the project?

We mainly plan to use PostgreSQL for structured dealership records (either dummy data or applicable ones we can find) and Microsoft Azure Blob Storage for historical files, photos, invoices and other data that should be retained outside of the relational database.

In terms of design, we would start by building an ER diagram for a hypothetical group of three dealerships. Some of the primary entities included will be dealerships, customers, vehicles, inventory records, sales transactions, trade-ins, service orders, and vehicle transfers. Thereafter, we would develop the logical relational schema by identifying the primary and foreign keys needed to connect these records while ensuring earlier transaction information is preserved.

One anticipated challenge is deciding how to represent a vehicle that appears at multiple dealerships. We know that a VIN identifies the vehicle, so we could potentially maintain one vehicle record and then use separate inventory or transfer records to show where it was located at different points in time. Customer information may be a bit less straightforward since two locations might have entered the same person's details differently, so we would want to explore how to identify possible duplicate profiles without incorrectly combining two different customers as that would result in seriously wrong decisions.

As for our data lake, referred to in part 2, we are considering storing original inventory exports, invoices, and service-related documents in Azure (so historical files), while PostgreSQL maintains the information needed to associate those files with respective corresponding transactions or vehicles. Since we won't have access to actual dealership customer records, we plan to use publicly available vehicle datasets alongside simulated dealership transactions - otherwise we will use dummy data. Finally, we would also keep information about which dealership or source system contributed to each record as it may help when investigating inconsistencies. 

Once the data is organized, our goal is to be able to use SQL queries to track a vehicle's history across locations, examine potential duplicate customer records, and compare inventory changes/activity between dealerships. The broader architecture would separate the operational database from the cloud data lake, while showing how the two could work together to support future reporting and analysis.

### 4. Who is the solution for?

We envision LotLink being useful primarily for small and mid-sized dealership groups that operate several locations but may not have a consistent way to access information collected across them. Larger dealerships may face similar issues but they are less likely to encounter such problems unless they are newer or transitioning systems - not to say that it can not happen otherwise, which it does. 

Here is a scenario that would be applicable internally at each dealership location: a salesperson might need to review a customer's earlier purchase before processing a specific trade-in, while at the same time, someone managing inventory could check whether a particular vehicle is available at another dealership or how long it has been at its current location. Service departments could also benefit from having access to the relevant vehicle history, particularly when the vehicle was originally sold somewhere else within the group since they would not have performed those earlier services. 

Here is a scenario that would be applicable for the larger organization as a whole: Management would be another potential user since they typically need access to records from multiple dealerships to review inventory and transaction activity without collecting separate reports from each location.

### 5. When would the system be used? (Use cases)

One situation would be when a dealership transfers a vehicle to another location. Suppose a vehicle has been sitting in inventory for several months and management decides to move it to a different dealership. We would want the database to record the transfer and update its current location without replacing its earlier inventory history, since the time it spent at the original location may still be useful when reviewing that vehicle's performance and price it is sold at.

Another example could be a customer returning to a different dealership for maintenance or a trade-in. The employee assisting that customer may not have access to the original transaction, or the customer's information may have been entered slightly differently at the other location. LotLink would allow staff to search for earlier records and review possible matches, rather than immediately creating another unrelated customer profile.

Ultimately, it has many uses in resolving issues related to disjointed information that are vital to the business - for example, what if a specific service that requires repeating was performed recently and was brought up again at another location for maintenance. If that history is not tied together, then service may think it is routine when it actually represents a serious problem with a certain part of the vehicle. 

Although our previous example captures a rather serious scenario, we would also want to retain completed sales and service transactions along with their supporting documents, so that someone reviewing an earlier transaction could retrieve the associated information even after the vehicle has left the dealership's inventory. Over time, these records could also help management examine whether certain vehicle types tend to remain unsold longer at one location than another - thus informing decisions about which vehicles to keep on the lot vs not. We aren't assuming the database would automatically determine where inventory should be transferred, but having a more complete history could provide a starting point for those decisions.

### 6. Where would the solution be used?

LotLink would operate within the internal data infrastructure of a dealership group, where individual locations could continue recording their own operations while also accessing information shared across the business. Our assumption is that the three dealerships we are operating on belong to the same ownership group, which would allow us to focus on the data integration problem without having to deal with the additional issues of unrelated businesses sharing customer information.

For the class project, this system will be executed using a local PostgreSQL database connected to a small Azure data lake. There will be three fictional dealerships, as mentioned before, and we will hopefully combine public vehicle information with dummy customer and transaction records (otherwise just dummy data), which should give us enough data to test how the relationships work across multiple locations.

If it works out as intended, the design may be able to accommodate additional locations without having to fundamentally change how customers, vehicles, and their histories are represented.