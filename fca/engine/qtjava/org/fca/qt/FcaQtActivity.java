package org.fca.qt;

import android.content.ClipData;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.OpenableColumns;
import android.util.Log;
import android.widget.Toast;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import org.qtproject.qt.android.bindings.QtActivity;

/** Desktop code only opens paths: files picked to be read are copied here and handed over as file:// URIs. */
public class FcaQtActivity extends QtActivity {
    private int openRequest = -1;

    @Override
    public void startActivityForResult(Intent intent, int code, Bundle options) {
        String action = intent.getAction();
        if (Intent.ACTION_OPEN_DOCUMENT.equals(action) || Intent.ACTION_GET_CONTENT.equals(action)) openRequest = code;
        super.startActivityForResult(intent, code, options);
    }

    @Override
    protected void onActivityResult(int code, int result, Intent data) {
        if (code == openRequest && result == RESULT_OK && data != null) {
            openRequest = -1;
            if (data.getData() != null) data.setDataAndType(copy(data.getData()), data.getType());
            ClipData clip = data.getClipData();
            if (clip != null) {
                ClipData copies = new ClipData(clip.getDescription(), new ClipData.Item(copy(clip.getItemAt(0).getUri())));
                for (int i = 1; i < clip.getItemCount(); i++) copies.addItem(new ClipData.Item(copy(clip.getItemAt(i).getUri())));
                data.setClipData(copies);
            }
        }
        super.onActivityResult(code, result, data);
    }

    // shortcut: copies on the UI thread and keeps every copy, so saving does not reach the original; move to a worker and prune if files get large
    private Uri copy(Uri uri) {
        if (!"content".equals(uri.getScheme())) return uri;
        try (Cursor cursor = getContentResolver().query(uri, new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null);
             InputStream input = getContentResolver().openInputStream(uri)) {
            String name = cursor != null && cursor.moveToFirst() ? cursor.getString(0) : null;
            name = name == null ? "" : new File(name).getName();
            if (name.isEmpty() || name.equals(".") || name.equals("..")) name = "file";
            File folder = new File(getFilesDir(), "imports/" + System.nanoTime());
            if (!folder.mkdirs()) throw new IOException("cannot create " + folder);
            File target = new File(folder, name);
            Files.copy(input, target.toPath());
            return Uri.fromFile(target);
        } catch (IOException | RuntimeException error) {
            Log.e("fca", "cannot copy " + uri, error);
            Toast.makeText(this, "No se pudo leer el archivo", Toast.LENGTH_LONG).show();
            return uri;
        }
    }
}
