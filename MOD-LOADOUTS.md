# Using mod loadouts in Vicehub

Loadouts are optional. To turn single mods on or off, use **My mods**. Saved lists live under **Advanced mods**.

## Build and apply

1. In **Browse Mods**, choose **New loadout**, enter a name, and select a launcher. Choose **Save & browse mods**.
2. Check the **Add to** selection before using the plus button. A checkmark means the mod belongs to that loadout. Clicking the checkmark removes it from the list.
3. Choose **Review & apply**. Check the launcher name, loader, additions, removals, and dependency sources. Choose **Install fixes and apply** to approve the proposed changes.
4. On **Home**, use **Check mods** on the launcher card. Confirm the mod's behavior in game after the file check.

Changing a saved list does not change the running game or the installed mods. Apply the list when you are ready. Close the game before switching.

## Use another launcher

Under **Advanced mods**, open the saved list and apply it to the destination launcher. The original list stays available. Each launcher should have its own runner and mods folders. When importing a previous session, unmanaged mod files are optional. Choose a loadout to transfer managed mods.

## Troubleshooting

| What you see | What to do |
| --- | --- |
| Two loaders required | Choose a VISE or ViceHook copy. Review which mods it leaves out. Your original stays intact. |
| Missing package or queued download | Import the correct ZIP or link the release in Browse. Edit the loadout to remove anything unavailable. |
| Missing or changed installed file | Open **Check mods** and use **Repair files** when offered. Vicehub checks the retained file against its recorded hash and backs up changed copies first. |
| Wrong folder | Reapply the loadout. Vicehub recognizes common archive wrappers and routes plugins for the selected loader. |
| Loader conflict | Review the conflicting loaders under **Check mods**. Resolving the conflict keeps VISE and stashes standalone ViceHook. |
| A different mod owns a file | Review file conflicts in Mod library. Select the intended owner or remove one mod from the loadout. |
| A dependency download fails | Import the matching release ZIP in Mod library and retry. Check that the release contains the required component. EXE installers require a manual run. |
| Files outside Vicehub | Review manually installed mods separately. Vanilla disables managed ZIP mods and recognized loaders. Unmanaged files or installer changes can remain. |

**Check mods** checks tracked files, known requirements and loader compatibility. A clean result cannot establish whether an in-game feature is functioning or whether an unknown dependency is needed. A switch that fails can leave downloaded packages in the library for a retry. If file recovery fails, the error gives the recovery folder.
