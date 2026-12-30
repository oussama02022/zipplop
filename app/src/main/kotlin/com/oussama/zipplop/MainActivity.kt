package com.oussama.zipplop

import android.content.pm.ApplicationInfo
import android.os.Build
import android.os.Bundle
import android.view.KeyEvent
import com.badlogic.gdx.Gdx
import android.view.WindowManager
import com.badlogic.gdx.backends.android.AndroidApplication
import com.badlogic.gdx.backends.android.AndroidApplicationConfiguration

class MainActivity : AndroidApplication() {
    private lateinit var game: ZipplopGame

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (event.keyCode != KeyEvent.KEYCODE_BACK) return super.dispatchKeyEvent(event)
        if (event.action == KeyEvent.ACTION_UP) Gdx.app.postRunnable { game.back() }
        return true
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Use the whole screen, including the area beside a camera notch
        if (Build.VERSION.SDK_INT >= 28) {
            window.attributes = window.attributes.apply {
                layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
            }
        }
        val config = AndroidApplicationConfiguration().apply {
            numSamples = 4 // smooth edges
            useImmersiveMode = true
        }
        // Test builds only: options used by the automatic tests
        val debuggable = applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE != 0
        val startWorld = if (debuggable) intent.getIntExtra("world", 0) else 0
        val auto = debuggable && intent.getBooleanExtra("auto", false)
        game = ZipplopGame(startWorld, stats = debuggable, autoPlay = auto)
        initialize(game, config)
    }
}
