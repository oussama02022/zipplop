package com.oussama.zipplop

import android.content.pm.ApplicationInfo
import android.os.Bundle
import com.badlogic.gdx.backends.android.AndroidApplication
import com.badlogic.gdx.backends.android.AndroidApplicationConfiguration

class MainActivity : AndroidApplication() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val config = AndroidApplicationConfiguration().apply {
            numSamples = 4 // smooth edges
            useImmersiveMode = true
        }
        // Test builds only: the automatic test can start in any world, tour them all, or show every mascot state
        val debuggable = applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE != 0
        val startWorld = if (debuggable) intent.getIntExtra("world", 0) else 0
        val tour = if (debuggable) intent.getIntExtra("tour", 0) else 0
        val showcase = debuggable && intent.getIntExtra("showcase", 0) == 1
        initialize(ZipplopGame(startWorld, tour, showcase), config)
    }
}
