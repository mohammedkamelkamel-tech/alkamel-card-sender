#!/usr/bin/env python3
from pathlib import Path

ROOT = Path.cwd()
MAIN = ROOT / "app/src/main/java/ye/alkamel/cardsender/MainActivity.kt"
BACKUP = ROOT / "app/src/main/java/ye/alkamel/cardsender/BackupManager.kt"

main = MAIN.read_text()
backup = BACKUP.read_text()

# MainActivity: request code
old = "    private val backupFolderRequestCode = 702\n"
new = old + "    private val numberMapBackupRequestCode = 703\n    private val numberMapRestoreRequestCode = 704\n"
if "numberMapBackupRequestCode" not in main:
    assert old in main, "MainActivity request-code anchor missing"
    main = main.replace(old, new, 1)

# MainActivity: route the dedicated restore picker result
anchor = "        if (requestCode == restoreRequestCode && resultCode == RESULT_OK) {\n"
block = """        if (requestCode == numberMapRestoreRequestCode && resultCode == RESULT_OK) {
            val uri = data?.data ?: return
            val result = BackupManager.restoreNumberMapBackup(this, uri)
            Toast.makeText(
                this,
                if (result) "تمت استعادة ربط الأرقام بنجاح" else "فشل استعادة ربط الأرقام أو الملف غير صالح",
                Toast.LENGTH_LONG
            ).show()
            if (result) showBackup()
            return
        }

"""
if "requestCode == numberMapRestoreRequestCode" not in main:
    assert anchor in main, "MainActivity restore-result anchor missing"
    main = main.replace(anchor, block + anchor, 1)

# Backup screen: compact, separate two-button row
anchor = '        addText("نصيحة: قبل الاستعادة، يفضل إنشاء نسخة احتياطية من البيانات الحالية.")\n'
block = """        addSectionTitle("نسخ احتياطي مستقل لربط الأرقام")
        addCompactNumberMapButtons()

"""
if "addCompactNumberMapButtons()" not in main:
    assert anchor in main, "Backup-screen insertion anchor missing"
    main = main.replace(anchor, block + anchor, 1)

# Add compact button helper before addBackButton
anchor = "    private fun addBackButton() {\n"
helper = """    private fun addCompactNumberMapButtons() {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            layoutDirection = View.LAYOUT_DIRECTION_RTL
        }
        fun compactButton(label: String, action: () -> Unit): TextView = TextView(this).apply {
            text = label
            textSize = 12.5f
            typeface = Typeface.DEFAULT_BOLD
            gravity = Gravity.CENTER
            setTextColor(Color.rgb(27, 91, 141))
            background = roundedBackground(Color.WHITE, Color.rgb(213, 224, 234), 1.dp())
            setPadding(6.dp(), 4.dp(), 6.dp(), 4.dp())
            setOnClickListener { action() }
        }
        val backupButton = compactButton("📥 نسخ ربط الأرقام") {
            val name = BackupManager.createNumberMapBackup(this)
            Toast.makeText(this, name?.let { "تم حفظ النسخة: $it" } ?: "تعذر إنشاء نسخة ربط الأرقام. تأكد من تحديد مسار النسخ الاحتياطية.", Toast.LENGTH_LONG).show()
            showBackup()
        }
        val restoreButton = compactButton("♻️ استعادة ربط الأرقام") {
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "text/plain"
            }
            startActivityForResult(intent, numberMapRestoreRequestCode)
        }
        row.addView(backupButton, LinearLayout.LayoutParams(0, 42.dp(), 1f).apply { setMargins(0, 0, 4.dp(), 0) })
        row.addView(restoreButton, LinearLayout.LayoutParams(0, 42.dp(), 1f).apply { setMargins(4.dp(), 0, 0, 0) })
        content.addView(row, LinearLayout.LayoutParams(-1, -2).apply { setMargins(0, 0, 0, 10.dp()) })
    }

"""
if "private fun addCompactNumberMapButtons()" not in main:
    assert anchor in main, "MainActivity helper insertion anchor missing"
    main = main.replace(anchor, helper + anchor, 1)

# BackupManager: add isolated number-map backup/restore APIs before resolverInsert
anchor = "    private fun resolverInsert(context: Context, collection: Uri, values: ContentValues): Uri? =\n"
api = """    fun createNumberMapBackup(context: Context): String? {
        val prefs = context.getSharedPreferences("settings", Context.MODE_PRIVATE)
        return try {
            val selectedTree = prefs.getString("backup_tree_uri", null)
                ?: throw IllegalStateException("حدد مسار النسخ الاحتياطية أولاً")
            val tree = DocumentFile.fromTreeUri(context, Uri.parse(selectedTree))
                ?: throw IllegalStateException("مسار النسخ الاحتياطية غير متاح")
            if (!tree.canWrite()) throw IllegalStateException("لا توجد صلاحية للكتابة في مسار النسخ الاحتياطية")
            val fileName = "number Jaib.txt"
            tree.findFile(fileName)?.delete()
            val file = tree.createFile("text/plain", fileName)
                ?: throw IllegalStateException("تعذر إنشاء ملف نسخة ربط الأرقام")
            val mappings = ContactMap.all(context)
            val text = buildString {
                append("NUMBER_JAIB_BACKUP_V1\\n")
                mappings.forEach { (alternate, phone) ->
                    append(Base64.encodeToString(alternate.toByteArray(Charsets.UTF_8), Base64.NO_WRAP))
                    append("|")
                    append(Base64.encodeToString(phone.toByteArray(Charsets.UTF_8), Base64.NO_WRAP))
                    append("\\n")
                }
            }
            context.contentResolver.openOutputStream(file.uri, "w")?.use {
                it.write(text.toByteArray(Charsets.UTF_8))
            } ?: throw IllegalStateException("تعذر فتح ملف النسخة")
            fileName
        } catch (e: Exception) {
            prefs.edit().putString("last_number_map_backup_error", e.localizedMessage ?: e.javaClass.simpleName).commit()
            null
        }
    }

    fun restoreNumberMapBackup(context: Context, uri: Uri): Boolean {
        return try {
            val mappings = mutableMapOf<String, String>()
            context.contentResolver.openInputStream(uri)?.bufferedReader(Charsets.UTF_8)?.use { reader ->
                val header = reader.readLine()
                if (header != "NUMBER_JAIB_BACKUP_V1") return false
                reader.forEachLine { line ->
                    if (line.isBlank()) return@forEachLine
                    val parts = line.split("|", limit = 2)
                    if (parts.size != 2) throw IllegalArgumentException("ملف ربط الأرقام غير صالح")
                    val alternate = String(Base64.decode(parts[0], Base64.DEFAULT), Charsets.UTF_8).trim()
                    val phone = String(Base64.decode(parts[1], Base64.DEFAULT), Charsets.UTF_8).trim()
                    if (alternate.isBlank() || phone.isBlank()) throw IllegalArgumentException("بيانات ربط غير صالحة")
                    mappings[alternate] = phone
                }
            } ?: return false
            val shared = context.getSharedPreferences("alternate_numbers", Context.MODE_PRIVATE)
            val editor = shared.edit()
            shared.all.keys.filter { it.startsWith("map_") }.forEach { editor.remove(it) }
            mappings.forEach { (alternate, phone) -> editor.putString("map_" + alternate, phone) }
            editor.commit()
        } catch (_: Exception) {
            false
        }
    }

"""
if "fun createNumberMapBackup(context: Context)" not in backup:
    assert anchor in backup, "BackupManager insertion anchor missing"
    backup = backup.replace(anchor, api + anchor, 1)

MAIN.write_text(main)
BACKUP.write_text(backup)
print("Patched dedicated Number Jaib backup/restore buttons and methods.")
