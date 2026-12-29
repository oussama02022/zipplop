package com.oussama.zipplop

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
        initialize(ZipplopGame(), config)
    }
}
