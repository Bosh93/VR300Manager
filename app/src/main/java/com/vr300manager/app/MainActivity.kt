package com.vr300manager.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.vr300manager.app.feature.inspector.ui.ProtocolInspectorScreen
import com.vr300manager.app.ui.theme.VR300ManagerTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            VR300ManagerTheme {
                ProtocolInspectorScreen()
            }
        }
    }
}
