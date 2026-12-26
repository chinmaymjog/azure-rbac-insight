# 📖 How-to guide: review Azure role assignments

Install and start the dashboard first; see the [README](../README.md#quick-start).

## 1. Export role assignments from the Azure Portal

Skip this step if you use live fetch.

1. In the Azure Portal, open the management group, subscription or resource group you want to review.
2. Open **Access control (IAM)** and select **Download role assignments**.
3. Choose what to include: **Inherited**, **At current scope** and **Children**. Tick all three for a full review. **Children** is not available on a management group.
4. Choose the **CSV** format, name the file and select **Start**.

Microsoft documents this under [List Azure role assignments using the Azure portal](https://learn.microsoft.com/azure/role-based-access-control/role-assignments-list-portal#download-role-assignments).

Without permission to read the directory (for example the Directory Readers role), the `DisplayName`, `SignInName` and `ObjectType` columns are blank. The export does not include assignments for deleted principals or classic administrators.

> [!CAUTION]
> Exports contain names, sign-in names and resource paths. Keep them out of Git repositories, issues and shared folders, and delete them when the review is done.

## 2. Load the data

In the sidebar choose **CSV Upload (Offline)** and drop in one or more files, or choose **Azure SDK (Live)**, select subscriptions and press **Fetch Data**.

### CSV columns

| Column | Required | Used for |
| :--- | :--- | :--- |
| `RoleDefinitionName` | Yes | Role filter, chart and table |
| `ObjectType` | Yes | Principal type filter, chart and table |
| `ObjectId` | Yes | Principal count |
| `DisplayName` | No | Principal name in the table (otherwise `ObjectId`) |
| `Scope` | No | Resource name (otherwise `Unknown`) |
| `Subscription` | No | Subscription filter (otherwise taken from the file name) |

Name your files after what they contain, for example `production.csv`: the name becomes the **Subscription** value. A trailing `_role-assignments...` part is removed.

## 3. Review

1. **Filter** in the sidebar by subscription, role and principal type. Everything is selected at first; clearing a filter shows no rows. Missing values appear as `Unknown` and are included until you deselect them.
2. **Check privileged access:** keep only roles such as `Owner`, `Contributor`, `User Access Administrator` and `Role Based Access Control Administrator`.
3. **Compare principal types:** look at users with direct assignments (groups are easier to manage) and at service principals with privileged roles.
4. **Find a principal or resource:** use the search icon in the table toolbar. Click a column header to sort.
5. **Keep a record:** the table toolbar can download the rows shown as a CSV file.

### Reading the numbers

- **Principals** counts distinct object IDs.
- **Resources** counts distinct resource names, which is the last part of each scope. Resources with the same name in different places count once.
- `Subscription Level` means the assignment is on a subscription or the root.
- **Top Roles** shows the ten most common roles in the filtered rows.
- Group members are not expanded: a group counts as one principal.

## Good practice

- An export or fetch is a snapshot. Repeat it for each review.
- Run `az logout` when you finish if the machine is shared.
- Press **Clear Cache / Reset** to drop loaded data, or stop the app.
